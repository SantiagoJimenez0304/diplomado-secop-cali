"""Agregación: Silver -> Gold (tablas de calidad de la información pública).

- `calidad_por_anio`: contratos, valor total y % que incumple cada regla, por año de firma.
- `resumen_por_entidad`: contratos, valor, prórrogas, adiciones y % con alertas por entidad.
- `resumen_reglas_calidad`: cuántos contratos incumplen cada regla y cuánto valor representan.

La tabla `contratos_priorizados` (puntaje del modelo) la escribe la etapa de entrenamiento.
"""
from __future__ import annotations

from pathlib import Path

import pandas as pd

from flows.common.logging import get_logger
from flows.common.paths import (
    GOLD,
    GOLD_CALIDAD_NAME,
    GOLD_ENTIDADES_NAME,
    GOLD_REGLAS_NAME,
    SILVER,
    SILVER_CONTRATOS_NAME,
)

log = get_logger(__name__)


def _reglas(df: pd.DataFrame) -> list[str]:
    return [c for c in df.columns if c.startswith("regla_")]


def build_calidad_por_anio(df: pd.DataFrame) -> pd.DataFrame:
    reglas = _reglas(df)
    agg = {"contratos": ("id_contrato", "size"),
           "valor_total_cop": ("valor_del_contrato", "sum"),
           "pct_incumple_alguna": ("incumple_alguna_regla", "mean"),
           "pct_con_prorroga": ("tiene_prorroga", "mean"),
           "pct_con_adicion_valor": ("tiene_adicion_valor", "mean")}
    agg.update({r: (r, "sum") for r in reglas})
    out = df.groupby("anio_firma").agg(**agg).reset_index()
    for c in ("pct_incumple_alguna", "pct_con_prorroga", "pct_con_adicion_valor"):
        out[c] = (out[c] * 100).round(2)
    return out


def build_resumen_por_entidad(df: pd.DataFrame, min_contratos: int = 100) -> pd.DataFrame:
    out = (
        df.groupby("nombre_entidad")
        .agg(contratos=("id_contrato", "size"),
             valor_total_cop=("valor_del_contrato", "sum"),
             valor_mediano_cop=("valor_del_contrato", "median"),
             pct_con_prorroga=("tiene_prorroga", "mean"),
             pct_con_adicion_valor=("tiene_adicion_valor", "mean"),
             contratos_con_alerta=("incumple_alguna_regla", "sum"),
             pct_con_alerta=("incumple_alguna_regla", "mean"))
        .reset_index()
    )
    out = out[out["contratos"] >= min_contratos]
    for c in ("pct_con_prorroga", "pct_con_adicion_valor", "pct_con_alerta"):
        out[c] = (out[c] * 100).round(2)
    out["contratos_con_alerta"] = out["contratos_con_alerta"].astype("int64")
    return out.sort_values("pct_con_alerta", ascending=False).reset_index(drop=True)


def build_resumen_reglas(df: pd.DataFrame) -> pd.DataFrame:
    rows = []
    for r in _reglas(df):
        sub = df[df[r] == 1]
        rows.append({"regla": r, "contratos": len(sub),
                     "pct_contratos": round(len(sub) / max(len(df), 1) * 100, 3),
                     "valor_reportado_cop": float(sub["valor_del_contrato"].sum())})
    return pd.DataFrame(rows).sort_values("contratos", ascending=False).reset_index(drop=True)


def run(silver_dir: Path = SILVER, gold_dir: Path = GOLD) -> dict[str, Path]:
    gold_dir = Path(gold_dir)
    gold_dir.mkdir(parents=True, exist_ok=True)
    df = pd.read_parquet(Path(silver_dir) / SILVER_CONTRATOS_NAME)
    tables = {
        GOLD_CALIDAD_NAME: build_calidad_por_anio(df),
        GOLD_ENTIDADES_NAME: build_resumen_por_entidad(df),
        GOLD_REGLAS_NAME: build_resumen_reglas(df),
    }
    paths = {}
    for name, table in tables.items():
        path = gold_dir / name
        table.to_parquet(path, index=False)
        paths[name] = path
    log.info("Gold listo: %s", ", ".join(paths))
    return paths


if __name__ == "__main__":
    run()
