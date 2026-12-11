"""Configuración del proyecto: valores por defecto + .env opcional."""
import os
from dataclasses import dataclass

from dotenv import load_dotenv

from flows.common.paths import ROOT

load_dotenv(ROOT / ".env")


@dataclass(frozen=True)
class Settings:
    socrata_domain: str
    socrata_app_token: str
    contratos_dataset: str
    adiciones_dataset: str
    ciudad: str
    fecha_desde: str
    fecha_hasta: str
    page_size: int
    contratos_local_path: str
    adiciones_local_path: str
    anio_corte_test: int
    contamination: float
    max_filas_entrenamiento: int
    random_state: int


def load_settings() -> Settings:
    return Settings(
        socrata_domain=os.getenv("SOCRATA_DOMAIN", "www.datos.gov.co"),
        socrata_app_token=os.getenv("SOCRATA_APP_TOKEN", ""),
        contratos_dataset=os.getenv("SECOP_CONTRATOS_DATASET", "jbjy-vk9h"),
        adiciones_dataset=os.getenv("SECOP_ADICIONES_DATASET", "cb9c-h8sn"),
        ciudad=os.getenv("SECOP_CIUDAD", "Cali"),
        fecha_desde=os.getenv("SECOP_FECHA_DESDE", "2020-01-01"),
        fecha_hasta=os.getenv("SECOP_FECHA_HASTA", "2026-01-01"),
        page_size=int(os.getenv("SOCRATA_PAGE_SIZE", "50000")),
        contratos_local_path=os.getenv("SECOP_CONTRATOS_LOCAL_PATH", ""),
        adiciones_local_path=os.getenv("SECOP_ADICIONES_LOCAL_PATH", ""),
        anio_corte_test=int(os.getenv("ANIO_CORTE_TEST", "2025")),
        contamination=float(os.getenv("CONTAMINATION", "0.01")),
        max_filas_entrenamiento=int(os.getenv("MAX_FILAS_ENTRENAMIENTO", "200000")),
        random_state=int(os.getenv("RANDOM_STATE", "42")),
    )


settings = load_settings()
