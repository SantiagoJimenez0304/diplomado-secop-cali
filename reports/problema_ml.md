# Problema de ML, prevención de fuga de datos y validación

## 1. Formulación
1. **Regresión (predictivo):** estimar el valor esperado (log10 COP) y la duración esperada (log10 días) de un contrato con la información disponible **el día de la firma**.
2. **Detección de anomalías:** un contrato es inusual cuando su valor o su duración reales se alejan mucho de lo esperado para contratos parecidos.
   * `z_valor` y `z_duracion` = (real − esperado − mediana) / MAD de los residuos de entrenamiento (escala robusta).
   * `puntaje_revision` (0–100) = rango percentil de la mayor de las dos desviaciones.
   * `anomalia_iforest` = Isolation Forest (contaminación 1 %) sobre montos, residuos, facturación, prórrogas y adiciones.
3. **Priorización:** **Alta** si incumple una regla o tiene un puntaje en el 1 % superior; **Media** si el puntaje está en el 5 % superior o el Isolation Forest lo marca; **Baja** en los demás casos.

## 2. Variables (solo información de la firma)
* **Categóricas:** entidad, tipo de contrato, modalidad, justificación, familia UNSPSC (6 caracteres), orden, sector, tipo de documento del proveedor, pyme, grupo, destino del gasto, origen de los recursos, si se puede prorrogar, pago adelantado.
* **Numéricas:** año y mes de firma, más la duración planeada (en el modelo de valor) o el valor (en el modelo de duración).
* **Excluidas por fuga de datos:** valor facturado y pagado, días adicionados, adiciones y estado del contrato, porque se conocen después de la firma. Solo se usan en el Isolation Forest y en las reglas, que describen el registro y no predicen.

## 3. Partición y entrenamiento
* **Partición temporal:** entrenamiento con contratos firmados entre 2020 y 2024 (muestra de 200,000 contratos limpios), prueba con 2025 (72,617 contratos limpios).
* Se entrena solo con contratos **limpios** (sin reglas incumplidas, con valor y duración mayores a 0), para que el modelo aprenda lo normal.
* `OrdinalEncoder` y `OneHotEncoder` se ajustan dentro del `Pipeline`, así que no hay fuga del conjunto de prueba.

| Objetivo | Modelo | R² | MAE (log10) | Error relativo mediano |
|---|---|---:|---:|---:|
| Valor | Mediana (baseline) | −0.0052 | 0.3364 | 55.15 % |
| Valor | Ridge + one-hot | 0.7599 | 0.1705 | 30.97 % |
| Valor | **HistGradientBoosting** | **0.8077** | **0.1579** | **28.54 %** |
| Duración | Mediana (baseline) | −0.1299 | 0.3213 | 62.90 % |
| Duración | Ridge + one-hot | 0.6262 | 0.1715 | 29.64 % |
| Duración | **HistGradientBoosting** | **0.6585** | **0.1565** | **23.00 %** |

## 4. Validación de la detección con errores simulados
No existen etiquetas oficiales de "registro erróneo", así que se simulan los errores típicos de digitación que documenta Colombia Compra (ceros de más o de menos) sobre contratos limpios de 2025: 726 casos de cada tipo, 3,630 en total, mezclados con los 72,617 originales.

| Métrica | Valor |
|---|---:|
| ROC-AUC del puntaje | 0.9900 |
| Precisión en el 1 % superior | 82.8 % |
| Recall en el 1 % superior | 17.6 % (el máximo posible es 21 %, porque el 1 % son 762 filas) |
| Precisión en el 5 % superior | 73.9 % |
| Recall en el 5 % superior | 77.6 % |
| Recall del Isolation Forest solo | 25.5 % |

| Error simulado | Detectado en el 5 % superior |
|---|---:|
| Valor ×100 | 99.6 % |
| Valor ÷100 | 99.9 % |
| Duración ×12 | 94.8 % |
| Valor ÷10 | 55.8 % |
| Valor ×10 | 38.2 % |

Un solo cero de más o de menos es más difícil de detectar, porque el valor sigue dentro de lo posible para algunos contratos parecidos.
