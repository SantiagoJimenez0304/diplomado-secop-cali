"""Ingesta: API de datos.gov.co (SECOP II) -> capa Bronze.

Descarga dos conjuntos de Colombia Compra Eficiente:
- SECOP II - Contratos Electrónicos (`jbjy-vk9h`), filtrado a la ciudad y fechas de firma
  configuradas. Solo se piden columnas sin datos personales.
- SECOP II - Adiciones (`cb9c-h8sn`), solo registros de tipo "Adicion en el valor".

Bronze guarda lo que entrega la API sin transformar (todo como texto) y un archivo de
metadatos con la consulta usada, fecha UTC, filas y huella SHA-256.
"""
from __future__ import annotations

import csv
import json
import shutil
from datetime import UTC, datetime
from pathlib import Path

from flows.common.config import settings
from flows.common.hashing import sha256_of
from flows.common.logging import get_logger
from flows.common.paths import (
    BRONZE,
    BRONZE_ADICIONES_NAME,
    BRONZE_CONTRATOS_NAME,
    BRONZE_METADATA_NAME,
)
from flows.common.socrata import iter_pages

log = get_logger(__name__)

# Columnas permitidas. Se excluyen a propósito los datos personales que publica la tabla:
# documento y nombre del proveedor, representante legal, ordenador del gasto, supervisor,
# cuentas bancarias y direcciones.
CONTRATOS_COLUMNS = [
    "id_contrato", "proceso_de_compra", "referencia_del_contrato",
    "nombre_entidad", "nit_entidad", "codigo_entidad", "departamento", "ciudad",
    "orden", "sector", "rama", "entidad_centralizada",
    "estado_contrato", "codigo_de_categoria_principal", "tipo_de_contrato",
    "modalidad_de_contratacion", "justificacion_modalidad_de",
    "fecha_de_firma", "fecha_de_inicio_del_contrato", "fecha_de_fin_del_contrato",
    "duraci_n_del_contrato", "objeto_del_contrato",
    "tipodocproveedor", "codigo_proveedor", "es_grupo", "es_pyme",
    "habilita_pago_adelantado", "liquidaci_n", "origen_de_los_recursos", "destino_gasto",
    "valor_del_contrato", "valor_de_pago_adelantado", "valor_facturado",
    "valor_pendiente_de_pago", "valor_pagado", "valor_pendiente_de_ejecucion",
    "dias_adicionados", "el_contrato_puede_ser_prorrogado",
    "presupuesto_general_de_la_nacion_pgn", "sistema_general_de_participaciones",
    "sistema_general_de_regal_as",
    "recursos_propios_alcald_as_gobernaciones_y_resguardos_ind_genas_",
    "recursos_de_credito", "recursos_propios", "ultima_actualizacion",
]
ADICIONES_COLUMNS = ["identificador", "id_contrato", "tipo", "descripcion", "fecharegistro"]


def contratos_where(ciudad: str, desde: str, hasta: str) -> str:
    return (
        f"ciudad = '{ciudad}' AND fecha_de_firma >= '{desde}T00:00:00' "
        f"AND fecha_de_firma < '{hasta}T00:00:00'"
    )


ADICIONES_WHERE = "tipo = 'Adicion en el valor'"


def download_to_csv(dataset: str, columns: list[str], where: str, dest: Path) -> int:
    """Descarga todas las páginas de una consulta y las escribe en CSV (UTF-8)."""
    dest.parent.mkdir(parents=True, exist_ok=True)
    tmp = dest.with_suffix(".part")
    total = 0
    with tmp.open("w", encoding="utf-8", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=columns, extrasaction="ignore")
        writer.writeheader()
        for page in iter_pages(
            settings.socrata_domain, dataset, columns, where,
            page_size=settings.page_size, app_token=settings.socrata_app_token,
        ):
            writer.writerows(page)
            total += len(page)
            log.info("%s: %d filas descargadas", dataset, total)
    tmp.replace(dest)
    return total


def run(out_dir: Path = BRONZE, skip_existing: bool = False) -> dict:
    out_dir = Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    jobs = {
        BRONZE_CONTRATOS_NAME: (
            settings.contratos_local_path, settings.contratos_dataset, CONTRATOS_COLUMNS,
            contratos_where(settings.ciudad, settings.fecha_desde, settings.fecha_hasta),
        ),
        BRONZE_ADICIONES_NAME: (
            settings.adiciones_local_path, settings.adiciones_dataset, ADICIONES_COLUMNS,
            ADICIONES_WHERE,
        ),
    }
    meta: dict[str, dict] = {}
    for name, (local, dataset, columns, where) in jobs.items():
        dest = out_dir / name
        if local:
            shutil.copyfile(local, dest)
            source = local
        elif skip_existing and dest.exists():
            source = "existente"
            log.info("Usando archivo existente: %s", dest)
        else:
            log.info("Descargando %s (%s) con filtro: %s", name, dataset, where)
            download_to_csv(dataset, columns, where, dest)
            source = f"https://{settings.socrata_domain}/resource/{dataset}.json"
        with dest.open(encoding="utf-8") as f:
            rows = sum(1 for _ in csv.reader(f)) - 1
        meta[name] = {"source": source, "where": where, "rows": rows, "sha256": sha256_of(dest)}

    metadata = {"ingested_at_utc": datetime.now(UTC).isoformat(), "datasets": meta}
    (out_dir / BRONZE_METADATA_NAME).write_text(
        json.dumps(metadata, indent=2, ensure_ascii=False), encoding="utf-8"
    )
    log.info("Bronze listo: %s", {k: v["rows"] for k, v in meta.items()})
    return metadata


if __name__ == "__main__":
    run()
