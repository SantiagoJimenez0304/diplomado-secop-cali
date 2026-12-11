"""Modelado: valor y duración esperados + detección de anomalías en contratos SECOP II.

1. Dos regresores predicen, con información disponible el día de la firma, el valor
   (log10 COP) y la duración (log10 días) esperados de cada contrato.
2. El residuo de cada modelo se estandariza de forma robusta (mediana y MAD del entrenamiento):
   |z| alto = el contrato se aleja mucho de lo esperado para contratos parecidos.
3. `puntaje_revision` (0-100) = rango percentil de la mayor desviación entre valor y duración.
   Un Isolation Forest aparte marca patrones conjuntos raros (montos, facturación, prórrogas).
4. Validación: se inyectan errores de digitación simulados (valor x10, x100, /10, /100 y
   duración x12) en contratos limpios del año de prueba y se mide si el puntaje los detecta.

Partición temporal: entrenamiento hasta `ANIO_CORTE_TEST - 1`, prueba en `ANIO_CORTE_TEST`.
"""
from __future__ import annotations

import json
import platform
from datetime import UTC, datetime
from pathlib import Path

import joblib
import numpy as np
import pandas as pd
import sklearn
from sklearn.compose import ColumnTransformer
from sklearn.dummy import DummyRegressor
from sklearn.ensemble import HistGradientBoostingRegressor, IsolationForest
from sklearn.impute import SimpleImputer
from sklearn.linear_model import Ridge
from sklearn.metrics import mean_absolute_error, r2_score, roc_auc_score
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import OneHotEncoder, OrdinalEncoder

from flows.common.config import settings
from flows.common.hashing import sha256_of
from flows.common.logging import get_logger
from flows.common.paths import (
    GOLD,
    GOLD_ANOMALIAS_NAME,
    MODEL_ANOMALIAS_NAME,
    MODEL_DURACION_NAME,
    MODEL_METADATA_NAME,
    MODEL_VALOR_NAME,
    MODELS,
    SILVER,
    SILVER_CONTRATOS_NAME,
)

log = get_logger(__name__)

CAT_FEATURES = [
    "nombre_entidad", "tipo_de_contrato", "modalidad_de_contratacion",
    "justificacion_modalidad_de", "categoria_familia", "orden", "sector", "tipodocproveedor",
    "es_pyme", "es_grupo", "destino_gasto", "origen_de_los_recursos",
    "el_contrato_puede_ser_prorrogado", "habilita_pago_adelantado",
]
BASE_NUM = ["anio_firma", "mes_firma"]
TARGETS = {
    # objetivo -> rasgo numérico extra conocido en la firma
    "log_valor": "log_duracion",
    "log_duracion": "log_valor",
}
IFOREST_FEATURES = [
    "log_valor", "log_duracion", "z_valor", "z_duracion", "ratio_facturado",
    "ratio_dias_adicionados", "n_adiciones_valor",
]
INYECCIONES = {"valor_x10": ("log_valor", 1.0), "valor_x100": ("log_valor", 2.0),
               "valor_div10": ("log_valor", -1.0), "valor_div100": ("log_valor", -2.0),
               "duracion_x12": ("log_duracion", np.log10(12))}


def features_for(target: str) -> tuple[list[str], list[str]]:
    return CAT_FEATURES, BASE_NUM + [TARGETS[target]]


def prepare_X(df: pd.DataFrame, cat: list[str], num: list[str]) -> pd.DataFrame:
    X = df[cat + num].copy()
    for c in cat:
        X[c] = X[c].astype("object").where(X[c].notna(), "SIN_DATO")
    for c in num:
        X[c] = pd.to_numeric(X[c], errors="coerce").astype(float)
    return X


def make_hgb(cat: list[str], num: list[str], random_state: int) -> Pipeline:
    pre = ColumnTransformer(
        [("cat", OrdinalEncoder(handle_unknown="use_encoded_value", unknown_value=np.nan,
                                max_categories=200), cat),
         ("num", "passthrough", num)],
        verbose_feature_names_out=False,
    )
    model = HistGradientBoostingRegressor(
        max_iter=400, learning_rate=0.08, max_leaf_nodes=63, l2_regularization=1.0,
        categorical_features=list(range(len(cat))), random_state=random_state,
    )
    return Pipeline([("pre", pre), ("model", model)])


def make_ridge(cat: list[str], num: list[str]) -> Pipeline:
    pre = ColumnTransformer(
        [("cat", OneHotEncoder(handle_unknown="ignore", min_frequency=50), cat),
         ("num", SimpleImputer(strategy="median"), num)],
    )
    return Pipeline([("pre", pre), ("model", Ridge(alpha=1.0))])


def training_mask(df: pd.DataFrame) -> pd.Series:
    """Contratos limpios para entrenar: sin reglas incumplidas y con valor y duración > 0."""
    return (
        (df["incumple_alguna_regla"] == 0)
        & (df["valor_del_contrato"] > 0)
        & (df["duracion_planeada_dias"] > 0)
        & df["anio_firma"].notna()
    )


def regression_metrics(y_true, y_pred) -> dict:
    err_rel = np.abs(10 ** (np.asarray(y_pred) - np.asarray(y_true)) - 1)
    return {
        "r2": round(float(r2_score(y_true, y_pred)), 4),
        "mae_log10": round(float(mean_absolute_error(y_true, y_pred)), 4),
        "error_relativo_mediano": round(float(np.median(err_rel)), 4),
    }


def robust_scale(residuals: pd.Series) -> tuple[float, float]:
    med = float(np.median(residuals))
    mad = float(np.median(np.abs(residuals - med))) * 1.4826
    return med, max(mad, 1e-6)


def add_anomaly_inputs(df: pd.DataFrame, models: dict, scales: dict) -> pd.DataFrame:
    out = df.copy()
    for target, short in (("log_valor", "valor"), ("log_duracion", "duracion")):
        cat, num = features_for(target)
        pred = models[target].predict(prepare_X(out, cat, num))
        out[f"{short}_esperado_log10"] = pred
        med, mad = scales[target]
        out[f"z_{short}"] = (out[target] - pred - med) / mad
    valor = out["valor_del_contrato"].where(out["valor_del_contrato"] > 0)
    out["ratio_facturado"] = (out["valor_facturado"] / valor).clip(upper=10).fillna(0)
    out["ratio_dias_adicionados"] = (
        out["dias_adicionados"] / out["duracion_planeada_dias"].where(
            out["duracion_planeada_dias"] > 0)
    ).clip(upper=10).fillna(0)
    return out


def priority_score(df: pd.DataFrame) -> pd.Series:
    """Puntaje 0-100: rango percentil de la mayor desviación (|z_valor| o |z_duracion|)."""
    parts = pd.DataFrame({
        "zv": df["z_valor"].abs().fillna(0).to_numpy(),
        "zd": df["z_duracion"].abs().fillna(0).to_numpy(),
    }, index=df.index)
    return (parts.rank(pct=True).max(axis=1) * 100).round(2)


def iforest_flag(df: pd.DataFrame, iforest: IsolationForest) -> np.ndarray:
    """1 = patrón conjunto inusual (montos, facturación, prórrogas) según Isolation Forest."""
    return (iforest.predict(df[IFOREST_FEATURES].fillna(0).to_numpy()) == -1).astype("int8")


def inject_errors(df: pd.DataFrame, n_per_type: int, random_state: int) -> pd.DataFrame:
    """Copias de contratos limpios con errores de digitación simulados."""
    rng = np.random.default_rng(random_state)
    pieces = []
    for kind, (col, shift) in INYECCIONES.items():
        idx = rng.choice(df.index, size=min(n_per_type, len(df)), replace=False)
        part = df.loc[idx].copy()
        part[col] = part[col] + shift
        if col == "log_valor":
            part["valor_del_contrato"] = 10 ** part["log_valor"]
        else:
            part["duracion_planeada_dias"] = 10 ** part["log_duracion"]
        part["error_inyectado"] = kind
        pieces.append(part)
    return pd.concat(pieces)


def run(silver_dir: Path = SILVER, models_dir: Path = MODELS, gold_dir: Path = GOLD) -> dict:
    silver_path = Path(silver_dir) / SILVER_CONTRATOS_NAME
    models_dir, gold_dir = Path(models_dir), Path(gold_dir)
    models_dir.mkdir(parents=True, exist_ok=True)
    gold_dir.mkdir(parents=True, exist_ok=True)
    rs = settings.random_state
    corte = settings.anio_corte_test

    df = pd.read_parquet(silver_path)
    clean = df[training_mask(df)]
    train = clean[clean["anio_firma"] < corte]
    test = clean[clean["anio_firma"] == corte]
    if len(train) > settings.max_filas_entrenamiento:
        train = train.sample(settings.max_filas_entrenamiento, random_state=rs)
    log.info("Entrenamiento: %d contratos (< %d); prueba: %d (%d)", len(train), corte,
             len(test), corte)

    models, scales, comparison = {}, {}, {}
    for target in TARGETS:
        cat, num = features_for(target)
        Xtr, ytr = prepare_X(train, cat, num), train[target]
        Xte, yte = prepare_X(test, cat, num), test[target]
        candidates = {
            "dummy_mediana": Pipeline([("model", DummyRegressor(strategy="median"))]),
            "ridge_onehot": make_ridge(cat, num),
            "hist_gradient_boosting": make_hgb(cat, num, rs),
        }
        results = {}
        for name, pipe in candidates.items():
            pipe.fit(Xtr, ytr)
            results[name] = regression_metrics(yte, pipe.predict(Xte))
            log.info("%s | %s: %s", target, name, results[name])
        comparison[target] = results
        models[target] = candidates["hist_gradient_boosting"]
        scales[target] = robust_scale(ytr - models[target].predict(Xtr))

    train_a = add_anomaly_inputs(train, models, scales)
    iforest = IsolationForest(n_estimators=300, contamination=settings.contamination,
                              random_state=rs).fit(train_a[IFOREST_FEATURES].fillna(0).to_numpy())

    # Validación con errores simulados en el año de prueba
    n_inj = max(200, len(test) // 100)
    injected = inject_errors(test, n_inj, rs)
    pool = pd.concat([test.assign(error_inyectado="ninguno"), injected])
    pool = add_anomaly_inputs(pool, models, scales)
    pool["puntaje_revision"] = priority_score(pool)
    pool["anomalia_iforest"] = iforest_flag(pool, iforest)
    y_inj = (pool["error_inyectado"] != "ninguno").astype(int)
    top1 = pool["puntaje_revision"] >= pool["puntaje_revision"].quantile(0.99)
    top5 = pool["puntaje_revision"] >= pool["puntaje_revision"].quantile(0.95)
    validation = {
        "n_contratos_prueba": len(test),
        "n_errores_inyectados": int(y_inj.sum()),
        "roc_auc": round(float(roc_auc_score(y_inj, pool["puntaje_revision"])), 4),
        "recall_top_1pct": round(float(top1[y_inj == 1].mean()), 4),
        "precision_top_1pct": round(float(y_inj[top1].mean()), 4),
        "precision_top_5pct": round(float(y_inj[top5].mean()), 4),
        "recall_iforest": round(float(pool.loc[y_inj == 1, "anomalia_iforest"].mean()), 4),
        "recall_top_5pct": round(float(top5[y_inj == 1].mean()), 4),
        "recall_top_5pct_por_tipo": {
            k: round(float(top5[pool["error_inyectado"] == k].mean()), 4) for k in INYECCIONES
        },
    }
    log.info("Validación con errores simulados: %s", validation)

    # Puntaje para todos los contratos (Gold)
    scored = add_anomaly_inputs(df, models, scales)
    scored["puntaje_revision"] = priority_score(scored)
    scored["anomalia_iforest"] = iforest_flag(scored, iforest)
    umbral_alta = scored["puntaje_revision"].quantile(0.99)
    umbral_media = scored["puntaje_revision"].quantile(0.95)
    scored["prioridad"] = np.select(
        [(scored["incumple_alguna_regla"] == 1) | (scored["puntaje_revision"] >= umbral_alta),
         (scored["puntaje_revision"] >= umbral_media) | (scored["anomalia_iforest"] == 1)],
        ["Alta", "Media"], default="Baja",
    )
    scored["valor_esperado"] = (10 ** scored["valor_esperado_log10"]).round(-3)
    scored["duracion_esperada_dias"] = (10 ** scored["duracion_esperado_log10"]).round(0)
    gold_cols = [
        "id_contrato", "proceso_de_compra", "nombre_entidad", "anio_firma", "tipo_de_contrato",
        "modalidad_de_contratacion", "estado_contrato", "valor_del_contrato", "valor_esperado",
        "duracion_planeada_dias", "duracion_esperada_dias", "z_valor", "z_duracion",
        "dias_adicionados", "n_adiciones_valor", "n_reglas_incumplidas", "puntaje_revision",
        "anomalia_iforest", "prioridad",
    ] + [c for c in scored.columns if c.startswith("regla_")]
    gold_path = gold_dir / GOLD_ANOMALIAS_NAME
    scored[gold_cols].sort_values("puntaje_revision", ascending=False).to_parquet(
        gold_path, index=False)

    joblib.dump(models["log_valor"], models_dir / MODEL_VALOR_NAME)
    joblib.dump(models["log_duracion"], models_dir / MODEL_DURACION_NAME)
    joblib.dump({"iforest": iforest, "scales": scales, "features": IFOREST_FEATURES},
                models_dir / MODEL_ANOMALIAS_NAME)
    metadata = {
        "trained_at_utc": datetime.now(UTC).isoformat(),
        "anio_corte_test": corte,
        "n_train": len(train),
        "n_test": len(test),
        "features": {t: features_for(t) for t in TARGETS},
        "comparacion_modelos": comparison,
        "validacion_errores_simulados": validation,
        "prioridad_conteos": scored["prioridad"].value_counts().to_dict(),
        "umbrales": {"alta_p99": float(umbral_alta), "media_p95": float(umbral_media)},
        "data_sha256": sha256_of(silver_path),
        "models_sha256": {
            n: sha256_of(models_dir / n)
            for n in (MODEL_VALOR_NAME, MODEL_DURACION_NAME, MODEL_ANOMALIAS_NAME)
        },
        "versions": {"python": platform.python_version(), "pandas": pd.__version__,
                     "scikit_learn": sklearn.__version__},
    }
    (models_dir / MODEL_METADATA_NAME).write_text(
        json.dumps(metadata, indent=2, ensure_ascii=False), encoding="utf-8")
    log.info("Modelos guardados. Prioridad: %s", metadata["prioridad_conteos"])
    return metadata


if __name__ == "__main__":
    run()
