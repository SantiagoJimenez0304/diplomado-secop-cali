# Model Card — `secop_modelos_v1`

## 1. Artefactos
* `models/secop_valor_esperado_v1.joblib`: Pipeline (`OrdinalEncoder` + `HistGradientBoostingRegressor`) que predice log10 del valor.
* `models/secop_duracion_esperada_v1.joblib`: el mismo esquema, para log10 de la duración en días.
* `models/secop_isolation_forest_v1.joblib`: Isolation Forest (300 árboles, contaminación 1 %) más las escalas robustas de los residuos.
* `models/secop_modelos_v1.metadata.json`: métricas, validación, umbrales, versiones y huellas SHA-256.
* **Entorno de referencia:** Python 3.13.18, pandas 3.0.5, scikit-learn 1.9.1.

## 2. Desempeño (contratos de 2025)
* **Valor esperado:** R² 0.808, error relativo mediano 28.5 %.
* **Duración esperada:** R² 0.659, error relativo mediano 23.0 %.
* **Detección de errores simulados:** ROC-AUC 0.990, precisión del 73.9 % y recall del 77.6 % en el 5 % superior.
* **Umbrales del puntaje:** Alta ≥ 99.47 (percentil 99), Media ≥ 97.28 (percentil 95).

## 3. Trazabilidad
* **Datos Silver de referencia:** `270a7f6036269a3d5d438822d180b6414d4b367481d4b94100f04f8c3748d3ca`.
* Las huellas de los CSV crudos están en `data/bronze/_ingestion_metadata.json`.
* Cada nueva descarga cambia las huellas, porque SECOP II se actualiza a diario.

## 4. Uso previsto y limitaciones
* **Uso previsto:** priorizar qué registros de SECOP II revisar primero, por ejemplo veedurías, oficinas de control interno o ejercicios académicos.
* **No** sirve para acusar corrupción ni para sancionar: una alerta indica un registro inusual o inconsistente, no una falta.
* El modelo aprende de los registros históricos de Cali. En otra ciudad o con entidades nuevas, el valor esperado es menos confiable.
* Las adiciones de los contratos recientes pueden no estar registradas todavía.
