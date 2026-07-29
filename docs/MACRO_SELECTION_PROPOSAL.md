# Propuesta de selección macro

- Estado: **PROPOSAL — NOT FROZEN**
- Fecha de auditoría: 2026-07-29
- Alcance: exactamente 15 variables nativas para revisión humana
- Efecto operativo: ninguno; no modifica configuración ni descarga históricos

## 1. Metodología

Se revisaron las 31 filas de `docs/MACRO_VARIABLE_CANDIDATES.md` con cuatro
criterios eliminatorios:

1. existencia del código o dataset en una fuente primaria oficial;
2. cobertura aproximada desde el inicio de train, 2009-05-07;
3. semántica económica y regla de agregación futura inequívocas;
4. reproducción común sin parámetros personales aparte de una API key
   declarada en `.env`.

Después se valoraron relevancia para Energy–Utilities, continuidad
metodológica, metadata de publicación, redundancia, mantenimiento y presencia
de frecuencias semanal, mensual y trimestral. La selección recomienda
conceptos, no autoriza aún su ingesta.

## 2. Fuentes oficiales consultadas

- FRED API: `fred/series` y `fred/series/observations`;
- páginas de series, releases y documentación de ALFRED de St. Louis Fed;
- EIA API v2 Technical Documentation y sus rutas de metadata;
- EIA Weekly Petroleum Status Report;
- EIA Weekly Natural Gas Storage Report y Natural Gas Monthly;
- EIA Electric Power Monthly y Forms EIA-826/861/861M;
- Federal Reserve G.17, BLS PPI/CPI/Employment y BEA GDP/GDP by Industry,
  servidos mediante FRED;
- Baker Hughes North America Rotary Rig Count y su FAQ oficial.

Referencias principales:

- <https://fred.stlouisfed.org/docs/api/fred/>
- <https://www.eia.gov/opendata/documentation.php>
- <https://www.eia.gov/petroleum/supply/weekly/>
- <https://www.eia.gov/naturalgas/storage/>
- <https://www.eia.gov/electricity/monthly/>
- <https://rigcount.bakerhughes.com/rig-count-faqs/>

No se usaron blogs, Kaggle, repositorios personales ni agregadores como fuente
de verdad.

## 3. Pruebas live mínimas

Las consultas fueron efímeras y no guardaron respuestas. Las llamadas FRED
excluyeron `api_key` de logs y documentación. Cada muestra de observaciones
pidió únicamente cinco filas.

### 3.1 FRED

| IDs | HTTP metadata/muestra | Frecuencia devuelta | Filas/números/nulos | Campos de muestra | Paginación completa |
|---|---|---|---|---|---|
| G01 | 200/200 | semanal | 5/5/0 | `date`, `realtime_start`, `realtime_end`, `value` | sí |
| G02–G05, G07–G12, E08, U03–U04 | 200/200 | mensual | 5/5/0 por serie | mismos cuatro campos | sí |
| G06, U05 | 200/200 | trimestral | 5/5/0 por serie | mismos cuatro campos | sí |
| R01–R04 | 400/no ejecutada | — | 0/0/0 | error oficial | no |

Los errores R01–R04 fueron: `Bad Request. The series does not exist.` Los
códigos siguen como `rejected_as_fred_code`.

Metadata live de los finalistas FRED:

| ID | Código | Unidad | Ajuste | Cobertura indicada |
|---|---|---|---|---|
| G01 | `ICSA` | Number | SA | 1967-01-07–2026-07-18 |
| G02 | `CPILFESL` | Index 1982-1984=100 | SA | 1957-01-01–2026-06-01 |
| G03 | `INDPRO` | Index 2017=100 | SA | 1919-01-01–2026-06-01 |
| G05 | `PAYEMS` | Thousands of Persons | SA | 1939-01-01–2026-06-01 |
| G06 | `GDPC1` | Billions of Chained 2017 Dollars | SAAR | 1947-01-01–2026-01-01 |
| E08 | `PPIDES` | Index Nov 2009=100 | SA | 2009-11-01–2026-06-01 |
| U03 | `IPUTIL` | Index 2017=100 | SA | 1939-01-01–2026-06-01 |
| U04 | `PCU221221` | Index Dec 2003=100 | NSA | 2003-12-01–2026-06-01 |
| U05 | `VAPGDPU` | Percent | NSA | 2005-01-01–2026-01-01 |

La reproducción FRED requiere la clave compartida por variable de entorno y
paginación para el historial; no requiere rutas o parámetros personales.

### 3.2 EIA y Baker Hughes

Las rutas de metadata de EIA se probaron sin persistencia. La API respondió
HTTP 403 con el mensaje oficial resumido `API_KEY_MISSING`: no existe
`EIA_API_KEY` configurada. No se alteró `.env` y no se utilizó una clave de
demostración. Por tanto, no se inventan recuentos de muestra API:

| IDs | Endpoint oficial | HTTP | Filas | Estructura esperada oficial | Paginación |
|---|---|---:|---:|---|---|
| E01–E04 | `/v2/seriesid/{series_id}` o ruta petroleum equivalente | 403 | 0 | `response.data`, periodo, valor, unidad, series | sí; JSON máx. 5.000 |
| E05 | `/v2/natural-gas/stor/wkly/data/` | 403 | 0 | periodo, región/proceso, valor, unidad | sí |
| E06 | `/v2/natural-gas/prod/sum/data/` | 403 | 0 | periodo, área/proceso, valor, unidad | sí |
| U01–U02 | `/v2/electricity/retail-sales/data/` | 403 | 0 | periodo, estado, sector, sales/price y unidades | sí |
| U06 | `/v2/electricity/electric-power-operational-data/data/` | 403 | 0 | periodo, ubicación, sector, combustible y valor | sí |
| U07 | `/v2/electricity/rto/region-data/data/` | 403 | 0 | timestamp, BA, tipo y valor | sí |

Las páginas oficiales EIA sí devolvieron HTTP 200 y muestran observaciones
numéricas y cobertura para E01 (1982–), E02 (1983–), E03 (1990–), E04
(1990–), E05 (1994–), E06 (1973–) y los productos mensuales de electricidad.
Eso valida el concepto, no sustituye la validación estructurada de la API.
Baker Hughes ofrece archivos oficiales semanales desde 2000, sin API key, pero
su archivo XLS/XLSX y sus cambios de formato elevan el coste de mantenimiento.

## 4. Comparación de distribuciones

| Opción | Global | Energy | Utilities | Frecuencias | Redundancia | Riesgo técnico | Valor sectorial | Dictamen |
|---|---:|---:|---:|---|---|---|---|---|
| A | 5 | 5 | 5 | semanal, mensual y trimestral | baja; excluye `TCU` por solape con `INDPRO` | medio: seis conceptos EIA pendientes de prueba con clave | equilibrado | **recomendada** |
| B | 6 | 4 | 5 | semanal, mensual y trimestral | mayor: mantiene `TCU` e `INDPRO` | medio | menor diversidad Energy | válida, no preferida |

La opción A conserva la misma representación por grupo y usa el quinto hueco
Energy para un índice oficial de precios. Su coste es aceptar que `PPIDES`
empieza en noviembre de 2009 y requiere una política explícita para los seis
primeros meses del train.

## 5. Propuesta exacta de 15 variables

| # | ID | Nombre | Grupo | Fuente y código/endpoint | Frecuencia | Unidad; ajuste | Tipo | Cobertura | Regla diaria futura | Política de disponibilidad | Motivo | Riesgo | Suplente |
|---:|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 1 | G01 | Initial Claims | global | ETA/FRED `ICSA` | semanal | Number; SA | count | 1967– | desagregación semanal conservando total | release FRED/ETA; latest vintage | pulso temprano del ciclo | revisiones | G08 |
| 2 | G02 | Core CPI | global | BLS/FRED `CPILFESL` | mensual | índice 1982-84=100; SA | index | 1957– | valor de referencia mensual | release CPI; latest vintage | inflación sin energía/alimentos | revisión estacional | G11 |
| 3 | G03 | Industrial Production | global | Fed/FRED `INDPRO` | mensual | índice 2017=100; SA | index | 1919– | promedio/referencia mensual | release G.17; latest vintage | actividad cíclica | revisiones | G04 |
| 4 | G05 | Nonfarm Payrolls | global | BLS/FRED `PAYEMS` | mensual | miles personas; SA | count | 1939– | endpoint/referencia mensual | Employment Situation; latest vintage | mercado laboral | benchmark revisions | G08 |
| 5 | G06 | Real GDP | global | BEA/FRED `GDPC1` | trimestral | bn chained 2017 USD; SAAR | flow_average | 1947– | promedio trimestral | GDP release; latest vintage | régimen macro trimestral | revisiones grandes | G09 |
| 6 | E01 | Commercial Crude Stocks ex SPR incl. lease | Energy | EIA `W_EPC0_SAX_NUS_MBBL` | semanal | thousand barrels; NSA | stock | 1982– | endpoint semanal | WPSR; lag calendario oficial | inventario petrolero | API pendiente con clave | E04 |
| 7 | E02 | U.S. Crude Field Production | Energy | EIA `WCRFPUS2` | semanal | thousand barrels/day; NSA | flow_average | 1983– | promedio semanal | WPSR; lag calendario oficial | oferta de crudo | estimación revisable | E06 |
| 8 | E05 | Lower 48 Working Gas Storage | Energy | EIA `/v2/natural-gas/stor/wkly/data/` | semanal | Bcf; NSA | stock | 1994– | endpoint semanal | jueves 10:30 ET; latest vintage | gas y generación eléctrica | facets por congelar | E04 |
| 9 | E06 | U.S. Dry Natural Gas Production | Energy | EIA `/v2/natural-gas/prod/sum/data/` | mensual | MMcf; NSA | flow_sum | 1973– | suma mensual | Natural Gas Monthly; lag declarado | oferta mensual gas | dato preliminar/revisado | E02 |
| 10 | E08 | PPI Final Demand Energy | Energy | BLS/FRED `PPIDES` | mensual | índice Nov 2009=100; SA | index | 2009-11– | referencia mensual | PPI release; latest vintage | canal de precios Energy | inicio posterior al train | E03 |
| 11 | U01 | Retail Electricity Sales, All Sectors | Utilities | EIA retail-sales `sales`, US/ALL | mensual | million kWh; NSA | flow_sum | 2001– | suma mensual | Electric Power Monthly; lag declarado | demanda final | mes de facturación | U06 |
| 12 | U02 | Average Retail Electricity Price, All Sectors | Utilities | EIA retail-sales `price`, US/ALL | mensual | cents/kWh; NSA | price | 2001– | promedio mensual | Electric Power Monthly; lag declarado | precio Utilities | ingreso/kWh, no tarifa | U04 |
| 13 | U03 | Industrial Production: Utilities | Utilities | Fed/FRED `IPUTIL` | mensual | índice 2017=100; SA | index | 1939– | referencia mensual | G.17; latest vintage | actividad sectorial | mezcla gas/electricidad | U06 |
| 14 | U04 | PPI by Industry: Utilities | Utilities | BLS/FRED `PCU221221` | mensual | índice Dec 2003=100; NSA | index | 2003– | referencia mensual | PPI release; latest vintage | costes/precios sectoriales | solape parcial con U02 | U02 |
| 15 | U05 | Utilities Value Added as % GDP | Utilities | BEA/FRED `VAPGDPU` | trimestral | percent; NSA | ratio | 2005– | referencia trimestral, bounds | GDP by Industry; latest vintage | dimensión trimestral sectorial | ratio revisable | U06 |

**Esta lista es una propuesta y no está congelada.**

## 6. Suplentes

| Grupo | Prioridad | Candidato | Motivo para mantenerlo |
|---|---:|---|---|
| global | 1 | G04 `TCU` | presión de capacidad; se excluye por redundancia con G03 |
| global | 2 | G08 `UNRATE` | alternativa estable a payrolls |
| Energy | 1 | E03 `WPULEUS3` en EIA | utilización física de refino |
| Energy | 2 | E04 `WGTSTUS1` en EIA | inventario de producto refinado |
| Energy | 3 | E07 Baker Hughes | inversión adelantada, con mayor coste de formato |
| Utilities | 1 | U06 EIA-923 | generación física, pero exige facets y QA adicionales |
| Utilities | 2 | U07 EIA-930 | gran resolución, pero solo desde aproximadamente 2015 |

## 7. Variables rechazadas o no seleccionadas

- R01–R04: inexistentes en FRED; permanecen
  `rejected_as_fred_code`. Los conceptos EIA se evalúan por separado.
- G04: redundante con G03 en el mismo release G.17.
- G07 y G10: tipos de interés disponibles diariamente como anchors.
- G08: redundante con G05 para una lista limitada.
- G09 y G12: relevantes pero menos directas para Energy–Utilities.
- G11: redundante con G02.
- E03 y E04: buenos suplentes, desplazados para diversificar gas y precios.
- E07: fuente oficial reproducible, pero archivo cambiante y sin API estable.
- U06: dimensionalidad y facets más complejos que U01/U03.
- U07: cobertura insuficiente para todo el train y frecuencia fuera del MVP.

## 8. Redundancias evitadas

No se incluyen simultáneamente `INDPRO` y `TCU`, Core CPI y PCEPI,
PAYEMS y UNRATE, ni tipos mensuales que ya estarán disponibles como anchors
diarios. U02 y U04 se conservan pese a su relación porque miden, respectivamente,
ingreso medio minorista por kWh y precios de producción de la industria.

## 9. Limitaciones de latest-vintage

`release_aware_latest_vintage` conserva una fecha de disponibilidad defendible,
pero usa el valor latest-vintage disponible en la descarga y no reconstruye lo
que cada release histórico contenía. Puede incorporar revisiones posteriores
en el valor. Esta limitación debe declararse en manifests, documentación y
evaluación. El cliente `strict_historical_vintages` queda preservado como
extensión futura, no como bloqueo del taller.

Para EIA, si no existe timestamp histórico por observación, se conservará el
calendario oficial de publicación y una precisión `date_only` o `inferred`
explícita; nunca se presentará como PIT estricto.

## 10. Decisiones que requieren aprobación humana

1. aceptar, corregir o rechazar la ADR 0003;
2. elegir A (5/5/5) o B (6/4/5);
3. aprobar los 15 IDs y al menos un suplente por grupo;
4. aceptar el hueco inicial de E08 o sustituirlo;
5. autorizar una prueba API EIA cuando exista una clave;
6. congelar facets, lags y unidades EIA antes de tocar configuración.

## 11. Texto propuesto para la ADR 0003

> Se aprueba `release_aware_latest_vintage` como modo obligatorio del taller,
> manteniendo `strict_historical_vintages` como extensión futura. Se aprueba
> provisionalmente la distribución 5 global / 5 Energy / 5 Utilities de
> `docs/MACRO_SELECTION_PROPOSAL.md`, condicionada a validar con una clave EIA
> los endpoints, facets, unidades y muestras de E01, E02, E05, E06, U01 y U02
> antes de congelar `configs/data/macro_mvp.yaml`.

Si no se acepta esa condición, la ADR debe permanecer `Proposed`; no se deben
reemplazar variables de forma implícita.

## 12. Siguiente acción después de la aprobación

Congelar el registry de exactamente 15 variables, registrar la decisión y solo
entonces modificar `configs/data/macro_mvp.yaml` y adaptar el pipeline de
frecuencia nativa. No corresponde iniciar la Fase 4.
