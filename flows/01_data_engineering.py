"""Ingeniería de datos: Bronze -> Silver (una fila por contrato, tipada y con reglas de calidad).

Pasos:
1. Contrato de columnas: si falta una columna obligatoria, el pipeline falla con mensaje claro.
2. Tipos: montos a número, fechas ISO a datetime, duración en texto ("9 Mes(es)") a días.
3. Categorías con una sola escritura (`terminado` -> `Terminado`).
4. Adiciones en valor: se cuentan por contrato y se extrae el monto cuando la descripción
   trae una cifra en pesos ("$3.645.000"). La descripción NO pasa a Silver porque a veces
   contiene nombres de personas.
5. Reglas de calidad (`regla_*`): banderas 0/1 explicables que marcan registros a revisar.
"""
from __future__ import annotations

import re
from pathlib import Path

import numpy as np
import pandas as pd

from flows.common.logging import get_logger
from flows.common.paths import (
    BRONZE,
    BRONZE_ADICIONES_NAME,
    BRONZE_CONTRATOS_NAME,
    SILVER,
    SILVER_CONTRATOS_NAME,
)

log = get_logger(__name__)

CONTRATOS_REQUIRED = [
    "id_contrato", "nombre_entidad", "tipo_de_contrato", "modalidad_de_contratacion",
    "fecha_de_firma", "fecha_de_inicio_del_contrato", "fecha_de_fin_del_contrato",
    "duraci_n_del_contrato", "valor_del_contrato", "valor_facturado", "valor_pagado",
    "dias_adicionados", "estado_contrato",
]
ADICIONES_REQUIRED = ["id_contrato", "tipo", "descripcion", "fecharegistro"]

MONTO_COLUMNS = [
    "valor_del_contrato", "valor_de_pago_adelantado", "valor_facturado",
    "valor_pendiente_de_pago", "valor_pagado", "valor_pendiente_de_ejecucion",
    "presupuesto_general_de_la_nacion_pgn", "sistema_general_de_participaciones",
    "sistema_general_de_regal_as",
    "recursos_propios_alcald_as_gobernaciones_y_resguardos_ind_genas_",
    "recursos_de_credito", "recursos_propios",
]
CATEGORY_COLUMNS = [
    "nombre_entidad", "orden", "sector", "rama", "entidad_centralizada", "estado_contrato",
    "tipo_de_contrato", "modalidad_de_contratacion", "justificacion_modalidad_de",
    "tipodocproveedor", "es_grupo", "es_pyme", "habilita_pago_adelantado", "liquidaci_n",
    "origen_de_los_recursos", "destino_gasto", "el_contrato_puede_ser_prorrogado",
]

# Umbrales de las reglas de calidad (documentados en reports/problema_ml.md)
VALOR_MINIMO_PLAUSIBLE = 100_000  # COP: por debajo suele faltar uno o más ceros
DIAS_INICIO_ANTES_FIRMA = 30
ANIOS_FIN_LEJANO = 10
RATIO_DURACION = 3.0
DIAS_DIFERENCIA_DURACION = 60
RATIO_ADICION_MAXIMA = 0.5  # Ley 80 de 1993, art. 40, parágrafo
# Tipos de contrato que pueden no tener valor (préstamo gratuito de bienes)
TIPOS_SIN_VALOR = {"Comodato"}

REGLAS = {
    "regla_valor_cero": "Valor del contrato en $0 o negativo (excepto comodatos)",
    "regla_valor_muy_bajo": "Valor menor a $100.000 (posibles ceros faltantes)",
    "regla_fin_antes_inicio": "Fecha de fin anterior a la de inicio",
    "regla_inicio_antes_firma": "Inicio más de 30 días antes de la firma",
    "regla_fin_lejano": "Fecha de fin más de 10 años después de la firma",
    "regla_duracion_inconsistente": "Duración declarada no coincide con las fechas",
    "regla_facturado_mayor_valor": "Valor facturado o pagado mayor que el del contrato",
    "regla_adicion_mayor_50": "Adición en valor mayor al 50 % del valor reportado",
}

_MONTO_PESOS = re.compile(r"\$\s*(\d{1,3}(?:[.,]\d{3})+|\d{4,})")
_DURACION = re.compile(r"^\s*(\d+(?:[.,]\d+)?)\s*(Dia|Día|Mes|Año|Ano|Semana|Hora)", re.IGNORECASE)
_DIAS_POR_UNIDAD = {"dia": 1, "día": 1, "mes": 30, "año": 365, "ano": 365, "semana": 7,
                    "hora": 1 / 24}


def validate_columns(df: pd.DataFrame, required: list[str], name: str) -> None:
    missing = [c for c in required if c not in df.columns]
    if missing:
        raise ValueError(f"Faltan columnas en {name}: {missing}")


def parse_duracion_dias(text: object) -> float:
    """`9 Mes(es)` -> 270; `15 Dia(s)` -> 15; `No definido` o `Dia(s)` -> NaN."""
    if text is None or pd.isna(text):
        return np.nan
    m = _DURACION.match(str(text))
    if not m:
        return np.nan
    n = float(m.group(1).replace(",", "."))
    return n * _DIAS_POR_UNIDAD[m.group(2).lower()]


def extract_monto_pesos(text: object) -> float:
    """Mayor cifra en pesos citada en la descripción (`$3.645.000` -> 3645000)."""
    if text is None or pd.isna(text):
        return np.nan
    montos = [int(re.sub(r"[.,]", "", x)) for x in _MONTO_PESOS.findall(str(text))]
    return float(max(montos)) if montos else np.nan


def _clean_text(s: pd.Series) -> pd.Series:
    out = s.astype("string").str.strip()
    return out.mask(out.isin(["", "No Definido", "No definido", "No aplica"]))


def resumen_adiciones(df_adic: pd.DataFrame, ids: set[str]) -> pd.DataFrame:
    """Una fila por contrato: número de adiciones en valor y monto extraído (si lo hay)."""
    validate_columns(df_adic, ADICIONES_REQUIRED, "adiciones")
    adic = df_adic[df_adic["id_contrato"].isin(ids)].copy()
    adic["monto"] = adic["descripcion"].map(extract_monto_pesos)
    out = adic.groupby("id_contrato").agg(
        n_adiciones_valor=("tipo", "size"),
        monto_adiciones_extraido=("monto", lambda s: s.sum(min_count=1)),
    )
    return out.reset_index()


def build_silver_contratos(df_raw: pd.DataFrame, df_adic: pd.DataFrame) -> pd.DataFrame:
    validate_columns(df_raw, CONTRATOS_REQUIRED, "contratos")
    df = df_raw.drop_duplicates("id_contrato").copy()

    for col in MONTO_COLUMNS:
        if col in df.columns:
            df[col] = pd.to_numeric(df[col], errors="coerce")
    df["dias_adicionados"] = pd.to_numeric(df["dias_adicionados"], errors="coerce").fillna(0)
    for col in CATEGORY_COLUMNS:
        if col in df.columns:
            df[col] = _clean_text(df[col])
    df["estado_contrato"] = df["estado_contrato"].str.capitalize()

    # Fechas
    for src, dst in (("fecha_de_firma", "fecha_firma"),
                     ("fecha_de_inicio_del_contrato", "fecha_inicio"),
                     ("fecha_de_fin_del_contrato", "fecha_fin")):
        df[dst] = pd.to_datetime(df[src], errors="coerce")
    df["anio_firma"] = df["fecha_firma"].dt.year.astype("Int64")
    df["mes_firma"] = df["fecha_firma"].dt.month.astype("Int64")

    # Duración: declarada (texto) y calculada con fechas
    df["duracion_declarada_dias"] = df["duraci_n_del_contrato"].map(parse_duracion_dias)
    df["duracion_fechas_dias"] = (df["fecha_fin"] - df["fecha_inicio"]).dt.days.astype("float")
    df["duracion_planeada_dias"] = df["duracion_fechas_dias"].where(
        df["duracion_fechas_dias"] > 0, df["duracion_declarada_dias"]
    )

    # Rasgos derivados conocidos el día de la firma
    df["categoria_familia"] = df["codigo_de_categoria_principal"].astype("string").str[:6]
    df["proveedor_persona_natural"] = df["tipodocproveedor"].isin(
        ["Cédula de Ciudadanía", "Cédula de Extranjería", "Pasaporte",
         "Permiso por Protección Temporal", "Tarjeta de Identidad"]
    ).astype("int8")
    # Sin valor o sin duración -> NaN (no 0), para no distorsionar los modelos
    df["log_valor"] = np.log10(df["valor_del_contrato"].where(df["valor_del_contrato"] > 0))
    df["log_duracion"] = np.log10(
        df["duracion_planeada_dias"].where(df["duracion_planeada_dias"] > 0)
    )

    # Adiciones en valor
    adic = resumen_adiciones(df_adic, set(df["id_contrato"]))
    df = df.merge(adic, on="id_contrato", how="left")
    df["n_adiciones_valor"] = df["n_adiciones_valor"].fillna(0).astype("int64")
    df["tiene_adicion_valor"] = (df["n_adiciones_valor"] > 0).astype("int8")
    df["tiene_prorroga"] = (df["dias_adicionados"] > 0).astype("int8")
    ratio = df["monto_adiciones_extraido"] / df["valor_del_contrato"].where(
        df["valor_del_contrato"] > 0
    )
    df["ratio_adicion_valor"] = ratio

    df = add_reglas_calidad(df)
    keep_out = ["duraci_n_del_contrato", "fecha_de_firma", "fecha_de_inicio_del_contrato",
                "fecha_de_fin_del_contrato"]
    return df.drop(columns=[c for c in keep_out if c in df.columns])


def add_reglas_calidad(df: pd.DataFrame) -> pd.DataFrame:
    """Reglas explicables: 1 = el registro incumple la regla y debe revisarse."""
    out = df.copy()
    valor = out["valor_del_contrato"]
    out["regla_valor_cero"] = (
        (valor.fillna(0) <= 0) & ~out["tipo_de_contrato"].isin(TIPOS_SIN_VALOR)
    ).astype("int8")
    out["regla_valor_muy_bajo"] = ((valor > 0) & (valor < VALOR_MINIMO_PLAUSIBLE)).astype("int8")
    out["regla_fin_antes_inicio"] = (out["fecha_fin"] < out["fecha_inicio"]).astype("int8")
    out["regla_inicio_antes_firma"] = (
        out["fecha_inicio"] < out["fecha_firma"] - pd.Timedelta(days=DIAS_INICIO_ANTES_FIRMA)
    ).astype("int8")
    out["regla_fin_lejano"] = (
        out["fecha_fin"] > out["fecha_firma"] + pd.DateOffset(years=ANIOS_FIN_LEJANO)
    ).astype("int8")
    dec, fec = out["duracion_declarada_dias"], out["duracion_fechas_dias"]
    ratio = (np.maximum(dec, fec) / np.minimum(dec, fec).clip(lower=1))
    out["regla_duracion_inconsistente"] = (
        dec.notna() & fec.notna() & (fec > 0) & (ratio > RATIO_DURACION)
        & ((dec - fec).abs() > DIAS_DIFERENCIA_DURACION)
    ).astype("int8")
    out["regla_facturado_mayor_valor"] = (
        (valor > 0)
        & ((out["valor_facturado"] > valor * 1.01) | (out["valor_pagado"] > valor * 1.01))
    ).astype("int8")
    out["regla_adicion_mayor_50"] = (
        out["ratio_adicion_valor"] > RATIO_ADICION_MAXIMA
    ).fillna(False).astype("int8")
    reglas = list(REGLAS)
    out["n_reglas_incumplidas"] = out[reglas].sum(axis=1).astype("int8")
    out["incumple_alguna_regla"] = (out["n_reglas_incumplidas"] > 0).astype("int8")
    return out


def run(bronze_dir: Path = BRONZE, silver_dir: Path = SILVER) -> Path:
    bronze_dir, silver_dir = Path(bronze_dir), Path(silver_dir)
    silver_dir.mkdir(parents=True, exist_ok=True)
    contratos = pd.read_csv(bronze_dir / BRONZE_CONTRATOS_NAME, dtype=str, keep_default_na=False,
                            low_memory=False)
    adiciones = pd.read_csv(bronze_dir / BRONZE_ADICIONES_NAME, dtype=str, keep_default_na=False,
                            low_memory=False)
    silver = build_silver_contratos(contratos, adiciones)
    path = silver_dir / SILVER_CONTRATOS_NAME
    silver.to_parquet(path, index=False)
    log.info(
        "Silver listo: %d contratos; %d con adición en valor; %d incumplen alguna regla",
        len(silver), int(silver["tiene_adicion_valor"].sum()),
        int(silver["incumple_alguna_regla"].sum()),
    )
    for regla in REGLAS:
        log.info("  %s: %d", regla, int(silver[regla].sum()))
    return path


if __name__ == "__main__":
    run()
