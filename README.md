# Detección Inteligente de Anomalías en Contratos Públicos de Santiago de Cali (SECOP II)

**Objetivo:** desarrollar un modelo de inteligencia artificial que analice los contratos públicos de Santiago de Cali registrados en SECOP II (2020–2025), prediga el valor y la duración esperados de cada contrato y detecte los registros inusuales o inconsistentes (errores de digitación, valores atípicos o adiciones fuera de la norma), para priorizar su revisión y mejorar la calidad de la información pública.

El proyecto aplica arquitectura Medallion (Bronze → Silver → Gold), ingesta reproducible por API, contratos de columnas, reglas de calidad explicables, modelos sin fuga de datos con partición temporal, validación con errores simulados, auditoría SHA-256, pruebas con `pytest` y estilo con `ruff`.

---

## 📊 Datos (Colombia Compra Eficiente, datos.gov.co)

| Conjunto | ID | Filtro | Filas descargadas |
|---|---|---|---:|
| [SECOP II – Contratos Electrónicos](https://www.datos.gov.co/Estad-sticas-Nacionales/SECOP-II-Contratos-Electr-nicos/jbjy-vk9h) | `jbjy-vk9h` | `ciudad = 'Cali'`, firma 2020–2025 | 327,376 |
| [SECOP II – Adiciones](https://www.datos.gov.co/Gastos-Gubernamentales/SECOP-II-Adiciones/cb9c-h8sn/about_data) | `cb9c-h8sn` | `tipo = 'Adicion en el valor'` | 263,438 (5,056 contratos de Cali) |

Se cruzan por `id_contrato`. **Privacidad:** no se descargan documento ni nombre del proveedor, representante legal, supervisor, ordenador del gasto ni cuentas bancarias; la descripción de las adiciones (que a veces trae nombres) se usa solo para extraer el monto y no pasa a Silver.

---

## 🏗️ Arquitectura

```text
flows/
├── 00_ingestion.py        # API SODA paginada -> data/bronze/*.csv + _ingestion_metadata.json (SHA-256)
├── 01_data_engineering.py # Tipos, duración en días, adiciones, 8 reglas de calidad -> data/silver
├── 03_aggregation.py      # Calidad por año, por entidad y por regla -> data/gold
├── 05_ml_models.py        # Valor/duración esperados, puntaje de revisión, Isolation Forest -> models/ + gold
├── common/                # config (.env), paths, logging, hashing, cliente Socrata
└── job.py                 # Orquestador: --stage ingestion|silver|gold|train|all
notebooks/                 # 02_exploracion, 04_modelado (solo lectura y gráficas)
reports/                   # conclusiones_eda.md, problema_ml.md, model_card.md
tests/                     # 19 pruebas (ingesta simulada, reglas, Gold, modelo de punta a punta)
```

---

## 🤖 Resultados (prueba = 72,617 contratos limpios firmados en 2025)

| Modelo | R² valor | Error relativo mediano valor | R² duración | Error relativo mediano duración |
|---|---:|---:|---:|---:|
| Mediana (baseline) | −0.01 | 55.2 % | −0.13 | 62.9 % |
| Ridge + one-hot | 0.76 | 31.0 % | 0.63 | 29.6 % |
| **HistGradientBoosting** | **0.81** | **28.5 %** | **0.66** | **23.0 %** |

**Detección de errores simulados** (3,630 errores inyectados: valor ×10, ×100, ÷10, ÷100 y duración ×12): ROC-AUC **0.99**; en el 5 % de mayor puntaje se encuentra el 77.6 % de los errores, con precisión del 73.9 %; los errores ×100 y ÷100 se detectan en más del 99 %.

**Priorización de los 327,376 contratos:** 5,325 de prioridad Alta (2,635 incumplen una regla y 2,690 tienen puntaje en el 1 % superior), 15,077 de prioridad Media y 306,974 de prioridad Baja.

---

## 🚀 Ejecución

```bash
python -m venv .venv
source .venv/bin/activate          # Windows: .venv\Scripts\activate
pip install -e ".[dev]"
cp .env.example .env               # opcional: poner SOCRATA_APP_TOKEN
python -m flows.job --stage all    # descarga (~6 min), Silver, Gold y modelos
pytest -q && ruff check .
```

Para no volver a descargar: `python -m flows.job --stage silver`, luego `gold` y `train`.

---

## 📄 Informes
* [Conclusiones del EDA y calidad de datos](reports/conclusiones_eda.md)
* [Problema de ML, reglas y validación](reports/problema_ml.md)
* [Ficha del modelo](reports/model_card.md)
