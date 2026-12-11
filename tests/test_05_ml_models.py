"""Pruebas del modelado: escala robusta, errores inyectados y ejecución de punta a punta."""
from __future__ import annotations

import importlib
import json

import numpy as np
import pandas as pd
from conftest import make_contratos_raw

de = importlib.import_module("flows.01_data_engineering")
ml = importlib.import_module("flows.05_ml_models")


def test_robust_scale_ignora_atipicos():
    med, mad = ml.robust_scale(pd.Series([0.0, 0.1, -0.1, 0.05, -0.05, 50.0]))
    assert abs(med) < 0.1 and mad < 1


def test_inject_errors_mueve_valor_en_potencias_de_diez():
    df = pd.DataFrame({"log_valor": [7.0] * 10, "log_duracion": [2.0] * 10,
                       "valor_del_contrato": [1e7] * 10, "duracion_planeada_dias": [100.0] * 10})
    inj = ml.inject_errors(df, 2, 0)
    x100 = inj[inj["error_inyectado"] == "valor_x100"]
    assert np.allclose(x100["log_valor"], 9.0) and np.allclose(x100["valor_del_contrato"], 1e9)


def test_run_de_punta_a_punta(tmp_path, adiciones_raw):
    raw = make_contratos_raw(n=1500, seed=7)
    silver = de.build_silver_contratos(raw, adiciones_raw)
    silver_dir = tmp_path / "silver"
    silver_dir.mkdir()
    silver.to_parquet(silver_dir / "contratos_silver.parquet", index=False)

    meta = ml.run(silver_dir=silver_dir, models_dir=tmp_path / "models", gold_dir=tmp_path / "gold")
    assert meta["comparacion_modelos"]["log_valor"]["hist_gradient_boosting"]["r2"] > 0.5
    assert meta["validacion_errores_simulados"]["roc_auc"] > 0.8
    priorizados = pd.read_parquet(tmp_path / "gold" / "contratos_priorizados.parquet")
    assert set(priorizados["prioridad"]) <= {"Alta", "Media", "Baja"}
    saved = json.loads((tmp_path / "models" / "secop_modelos_v1.metadata.json").read_text())
    assert saved["anio_corte_test"] == 2025
