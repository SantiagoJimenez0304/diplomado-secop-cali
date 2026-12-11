"""Pruebas de la capa Silver: tipos, duración, adiciones y reglas de calidad."""
from __future__ import annotations

import importlib

import numpy as np
import pandas as pd
import pytest

de = importlib.import_module("flows.01_data_engineering")


@pytest.mark.parametrize(
    "texto,dias",
    [("9 Mes(es)", 270), ("15 Dia(s)", 15), ("2 Año(s)", 730), ("3 Semana(s)", 21)],
)
def test_parse_duracion_dias(texto, dias):
    assert de.parse_duracion_dias(texto) == dias


def test_parse_duracion_sin_numero_es_nan():
    assert np.isnan(de.parse_duracion_dias("Dia(s)"))
    assert np.isnan(de.parse_duracion_dias("No definido"))


def test_extract_monto_pesos():
    assert de.extract_monto_pesos("la suma de TRES MILLONES ($3.645.000) mcte") == 3_645_000
    assert de.extract_monto_pesos("adicionar un total $50000000 con el fin") == 50_000_000
    assert np.isnan(de.extract_monto_pesos("Sin Descripción"))


def test_build_silver_tipos_y_adiciones(contratos_raw, adiciones_raw):
    silver = de.build_silver_contratos(contratos_raw, adiciones_raw)
    assert len(silver) == len(contratos_raw)
    assert silver["valor_del_contrato"].dtype.kind in "if"
    assert silver["estado_contrato"].iloc[0] == "Terminado"
    fila = silver.set_index("id_contrato").loc["CO1.PCCNTR.0"]
    assert fila["n_adiciones_valor"] == 2  # la adición de otra ciudad no se cuenta
    assert fila["monto_adiciones_extraido"] == 3_645_000
    assert "descripcion" not in silver.columns  # puede traer nombres de personas


def test_reglas_detectan_errores_y_respetan_comodato(contratos_raw, adiciones_raw):
    raw = contratos_raw.copy()
    raw.loc[1, "valor_del_contrato"] = "0"
    raw.loc[2, ["valor_del_contrato", "tipo_de_contrato"]] = ["0", "Comodato"]
    raw.loc[3, "valor_del_contrato"] = "4500"
    raw.loc[4, "fecha_de_fin_del_contrato"] = "2000-01-01T00:00:00.000"
    raw.loc[5, "valor_facturado"] = str(int(float(raw.loc[5, "valor_del_contrato"])) * 2)
    raw.loc[6, "duraci_n_del_contrato"] = "20 Año(s)"
    silver = de.build_silver_contratos(raw, adiciones_raw).set_index("id_contrato")
    assert silver.loc["CO1.PCCNTR.1", "regla_valor_cero"] == 1
    assert silver.loc["CO1.PCCNTR.2", "regla_valor_cero"] == 0  # comodato sin valor es normal
    assert pd.isna(silver.loc["CO1.PCCNTR.2", "log_valor"])
    assert silver.loc["CO1.PCCNTR.3", "regla_valor_muy_bajo"] == 1
    assert silver.loc["CO1.PCCNTR.4", "regla_fin_antes_inicio"] == 1
    assert silver.loc["CO1.PCCNTR.5", "regla_facturado_mayor_valor"] == 1
    assert silver.loc["CO1.PCCNTR.6", "regla_duracion_inconsistente"] == 1
    assert silver.loc["CO1.PCCNTR.10", "incumple_alguna_regla"] == 0


def test_contrato_de_columnas(contratos_raw, adiciones_raw):
    with pytest.raises(ValueError, match="Faltan columnas en contratos"):
        de.build_silver_contratos(contratos_raw.drop(columns=["valor_del_contrato"]),
                                  adiciones_raw)
