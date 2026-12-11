"""Datos sintéticos con la forma de SECOP II para las pruebas."""
from __future__ import annotations

import numpy as np
import pandas as pd
import pytest


def make_contratos_raw(n: int = 400, seed: int = 42) -> pd.DataFrame:
    rng = np.random.default_rng(seed)
    anios = rng.integers(2021, 2026, size=n)
    meses = rng.integers(1, 12, size=n)
    dur_meses = rng.integers(1, 12, size=n)
    firma = pd.to_datetime([f"{a}-{m:02d}-10T10:00:00" for a, m in zip(anios, meses, strict=True)])
    inicio = firma + pd.Timedelta(days=2)
    fin = inicio + pd.to_timedelta(dur_meses * 30, unit="D")
    tipo = rng.choice(["Prestación de servicios", "Obra", "Suministros"], size=n, p=[.8, .1, .1])
    base = np.where(tipo == "Obra", 3e8, 4e6)
    valor = (base * dur_meses * rng.uniform(0.8, 1.2, size=n)).round(0)
    return pd.DataFrame({
        "id_contrato": [f"CO1.PCCNTR.{i}" for i in range(n)],
        "proceso_de_compra": [f"CO1.BDOS.{i}" for i in range(n)],
        "nombre_entidad": rng.choice(["ENTIDAD A", "ENTIDAD B", "ENTIDAD C"], size=n),
        "orden": "Territorial", "sector": "Servicio Público", "rama": "Ejecutivo",
        "entidad_centralizada": "Centralizada", "estado_contrato": "terminado",
        "codigo_de_categoria_principal": "V1.80111600", "tipo_de_contrato": tipo,
        "modalidad_de_contratacion": "Contratación directa",
        "justificacion_modalidad_de": "Servicios profesionales",
        "fecha_de_firma": firma.strftime("%Y-%m-%dT%H:%M:%S.000"),
        "fecha_de_inicio_del_contrato": inicio.strftime("%Y-%m-%dT%H:%M:%S.000"),
        "fecha_de_fin_del_contrato": fin.strftime("%Y-%m-%dT%H:%M:%S.000"),
        "duraci_n_del_contrato": [f"{d} Mes(es)" for d in dur_meses],
        "tipodocproveedor": "Cédula de Ciudadanía", "es_grupo": "No", "es_pyme": "No",
        "habilita_pago_adelantado": "No", "liquidaci_n": "No",
        "origen_de_los_recursos": "Distribuido", "destino_gasto": "Inversión",
        "valor_del_contrato": valor.astype(int).astype(str), "valor_facturado": "0",
        "valor_pagado": "0", "dias_adicionados": "0", "el_contrato_puede_ser_prorrogado": "No",
    })


@pytest.fixture
def contratos_raw() -> pd.DataFrame:
    return make_contratos_raw()


@pytest.fixture
def adiciones_raw() -> pd.DataFrame:
    return pd.DataFrame({
        "identificador": ["A1", "A2", "A3"],
        "id_contrato": ["CO1.PCCNTR.0", "CO1.PCCNTR.0", "OTRA.CIUDAD.9"],
        "tipo": ["Adicion en el valor"] * 3,
        "descripcion": ["se adiciona la suma de ($3.645.000)", "Sin Descripción", "$ 9.000.000"],
        "fecharegistro": ["2023-05-01T00:00:00.000"] * 3,
    })
