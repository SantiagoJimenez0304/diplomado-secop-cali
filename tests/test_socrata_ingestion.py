"""Pruebas de la ingesta por API (sin red: se simulan las páginas)."""
from __future__ import annotations

import csv
import importlib
import urllib.parse

from flows.common import socrata

ingestion = importlib.import_module("flows.00_ingestion")


def test_build_url_codifica_parametros():
    url = socrata.build_url("www.datos.gov.co", "jbjy-vk9h", {"$where": "ciudad = 'Cali'"})
    assert url.startswith("https://www.datos.gov.co/resource/jbjy-vk9h.json?")
    assert urllib.parse.parse_qs(urllib.parse.urlparse(url).query)["$where"] == ["ciudad = 'Cali'"]


def test_iter_pages_pagina_hasta_pagina_incompleta(monkeypatch):
    calls = []

    def fake_get_json(url, app_token="", **_):
        offset = int(urllib.parse.parse_qs(urllib.parse.urlparse(url).query)["$offset"][0])
        calls.append(offset)
        return [{"id": i} for i in range(offset, min(offset + 2, 5))]

    monkeypatch.setattr(socrata, "get_json", fake_get_json)
    pages = list(socrata.iter_pages("d", "x", ["id"], "1=1", page_size=2, pause=0))
    assert [len(p) for p in pages] == [2, 2, 1]
    assert calls == [0, 2, 4]


def test_contratos_where_filtra_ciudad_y_fechas():
    where = ingestion.contratos_where("Cali", "2020-01-01", "2026-01-01")
    assert "ciudad = 'Cali'" in where and "fecha_de_firma < '2026-01-01T00:00:00'" in where


def test_columnas_descargadas_no_incluyen_datos_personales():
    prohibidas = {"documento_proveedor", "proveedor_adjudicado", "nombre_representante_legal",
                  "n_mero_de_cuenta", "nombre_supervisor", "nombre_ordenador_del_gasto"}
    assert prohibidas.isdisjoint(ingestion.CONTRATOS_COLUMNS)


def test_download_to_csv_escribe_todas_las_paginas(monkeypatch, tmp_path):
    def fake_pages(*_, **__):
        yield [{"id_contrato": "1", "extra": "x"}]
        yield [{"id_contrato": "2"}]

    monkeypatch.setattr(ingestion, "iter_pages", fake_pages)
    dest = tmp_path / "out.csv"
    total = ingestion.download_to_csv("x", ["id_contrato"], "1=1", dest)
    with dest.open(encoding="utf-8") as f:
        rows = list(csv.DictReader(f))
    assert total == 2 and [r["id_contrato"] for r in rows] == ["1", "2"]
