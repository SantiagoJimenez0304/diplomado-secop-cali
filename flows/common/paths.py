"""Rutas y nombres de archivos del proyecto (sin rutas absolutas)."""
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
DATA = ROOT / "data"
BRONZE = DATA / "bronze"
SILVER = DATA / "silver"
GOLD = DATA / "gold"
MODELS = ROOT / "models"
REPORTS = ROOT / "reports"

BRONZE_CONTRATOS_NAME = "secop2_contratos_cali.csv"
BRONZE_ADICIONES_NAME = "secop2_adiciones_valor.csv"
BRONZE_METADATA_NAME = "_ingestion_metadata.json"

SILVER_CONTRATOS_NAME = "contratos_silver.parquet"

GOLD_CALIDAD_NAME = "calidad_por_anio.parquet"
GOLD_ENTIDADES_NAME = "resumen_por_entidad.parquet"
GOLD_REGLAS_NAME = "resumen_reglas_calidad.parquet"
GOLD_ANOMALIAS_NAME = "contratos_priorizados.parquet"

MODEL_VALOR_NAME = "secop_valor_esperado_v1.joblib"
MODEL_DURACION_NAME = "secop_duracion_esperada_v1.joblib"
MODEL_ANOMALIAS_NAME = "secop_isolation_forest_v1.joblib"
MODEL_METADATA_NAME = "secop_modelos_v1.metadata.json"
