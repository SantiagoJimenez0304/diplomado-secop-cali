"""Pruebas de la capa Gold."""
from __future__ import annotations

import importlib

de = importlib.import_module("flows.01_data_engineering")
agg = importlib.import_module("flows.03_aggregation")


def test_tablas_gold(contratos_raw, adiciones_raw):
    raw = contratos_raw.copy()
    raw.loc[1, "valor_del_contrato"] = "0"
    silver = de.build_silver_contratos(raw, adiciones_raw)

    cal = agg.build_calidad_por_anio(silver)
    assert cal["contratos"].sum() == len(silver)
    assert cal["regla_valor_cero"].sum() == 1

    reglas = agg.build_resumen_reglas(silver)
    assert set(reglas["regla"]) == set(de.REGLAS)

    ent = agg.build_resumen_por_entidad(silver, min_contratos=1)
    assert ent["contratos"].sum() == len(silver)
