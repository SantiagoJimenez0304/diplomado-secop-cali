# Conclusiones del EDA: calidad de los contratos SECOP II de Santiago de Cali (2020–2025)

Datos descargados el 10 de diciembre de 2026 desde datos.gov.co: 327,376 contratos con `ciudad = 'Cali'` firmados entre 2020 y 2025, y 263,438 adiciones en valor de todo el país (6,015 corresponden a 5,056 contratos de Cali).

## 1. Cómo son los contratos
* El 94.4 % (309,199) son de **prestación de servicios**, casi todos por contratación directa y con personas naturales (91 % con cédula).
* El valor mediano es de $13.4 millones. El 1 % más alto supera los $1,186 millones y el máximo reportado es de $600,000 millones.
* La duración planeada mediana es de 97 días.
* El 8.1 % de los contratos (26,614) tuvo prórroga (`dias_adicionados > 0`) y el 1.5 % (5,056) tuvo adición en valor.

| Año | Contratos | Valor total (billones COP) | % con alguna alerta | % con prórroga | % con adición en valor |
|---|---:|---:|---:|---:|---:|
| 2020 | 32,208 | 1.94 | 1.32 | 7.57 | 3.54 |
| 2021 | 50,095 | 4.10 | 0.93 | 3.87 | 1.97 |
| 2022 | 54,451 | 5.13 | 0.65 | 6.89 | 1.63 |
| 2023 | 58,939 | 4.84 | 0.64 | 9.32 | 1.42 |
| 2024 | 58,341 | 4.78 | 0.65 | 5.91 | 0.91 |
| 2025 | 73,342 | 8.41 | 0.87 | 13.01 | 0.92 |

Las adiciones de 2024–2025 pueden estar subestimadas: muchos de esos contratos todavía no terminaban cuando se descargaron los datos.

## 2. Reglas de calidad incumplidas (2,635 contratos, 0.8 %)
| Regla | Contratos | Valor reportado (COP) |
|---|---:|---:|
| Duración declarada no coincide con las fechas | 1,516 | 764 mil millones |
| Inicio más de 30 días antes de la firma | 447 | 36.7 mil millones |
| Valor en $0 (excepto comodatos) | 371 | 0 |
| Adición en valor mayor al 50 % del valor reportado | 204 | 179 mil millones |
| Fecha de fin más de 10 años después de la firma | 70 | 2.54 billones |
| Valor menor a $100,000 | 44 | 0.2 millones |
| Facturado o pagado mayor que el valor del contrato | 35 | 2.9 mil millones |
| Fecha de fin anterior a la de inicio | 6 | 31 millones |

Hallazgos:
* **Los comodatos no son error.** 508 de los 879 contratos en $0 son comodatos (préstamos gratuitos de bienes), así que se excluyen de la regla.
* **Algunas alertas vienen de una sola entidad.** 403 de los 447 contratos que "inician antes de la firma" son de la Regional de Aseguramiento en Salud No. 4, donde el 33.7 % de los contratos tiene alerta. Esto indica una práctica de registro de esa entidad y no errores aislados.
* **Contratos de largo plazo.** Los 70 contratos con fin a más de 10 años suman 2.54 billones. Pueden ser concesiones reales o fechas mal digitadas, y deben revisarse uno a uno.

## 3. Limitaciones
* El campo `ciudad` es la sede de la entidad: incluye entidades departamentales y nacionales con sede en Cali (Gobernación, CVC, Policía).
* El monto de las adiciones solo se pudo extraer del texto en el 16 % de los casos. La regla del 50 % usa el valor reportado del contrato, que puede incluir o no las adiciones, así que es una alerta para revisar y no una prueba de incumplimiento de la Ley 80.
* Una alerta no significa corrupción: significa que el registro debe revisarse.
