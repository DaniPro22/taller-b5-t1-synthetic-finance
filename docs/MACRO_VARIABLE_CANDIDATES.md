# Matriz de candidatos macro

- Estado: **PROPOSAL — NOT FROZEN**
- Fecha de metadata: 2026-07-29
- Objetivo: preparar la revisión humana de exactamente 15 variables
- Efecto operativo: ninguno; este documento no modifica configuración ni
  autoriza descargas

La matriz usa exclusivamente metadata oficial consultada en FRED y en los
catálogos/documentación de EIA. No se descargaron observaciones completas. En
EIA, toda ruta marcada como pendiente requiere descubrir y congelar frecuencia,
facets y columnas antes de convertirse en configuración.

Estados utilizados:

- `technically_valid_fred`: el código y su schema se validaron live;
- `candidate`: candidato defendible pendiente de aprobación y QA;
- `alternative`: opción válida que compite con otra candidata;
- `metadata_pending`: concepto relevante cuyo endpoint/facets aún no están
  congelados;
- `rejected_as_fred_code`: el código fue rechazado por `fred/series`; no
  significa que el concepto no exista en otra fuente.

## Candidatos globales

| candidate_id | Nombre | Grupo | Fuente oficial | Código/endpoint | Frecuencia | Unidad | Ajuste estacional | Tipo económico | Cobertura estimada | Metadata de publicación | Reproducibilidad | Agregación diaria futura | Ventaja | Limitación | Estado propuesto | Posible sustituto |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| G01 | Initial Claims | global | U.S. Employment and Training Administration vía FRED | `ICSA` | semanal, fin sábado | número | ajustada | count/flow | 1967–actualidad, validada | metadata FRED y calendario semanal; fecha exacta a conservar | alta | suma o promedio semanal a decidir por semántica del modelo | indicador temprano del ciclo | revisiones y volatilidad extraordinaria | `technically_valid_fred` | `CCSA` si se aprobara claims continuados |
| G02 | Core CPI | global | BLS vía FRED | `CPILFESL` | mensual | índice 1982–84=100 | ajustada | index | 1957–actualidad, validada | release CPI oficial; fecha de publicación verificable | alta | valor de referencia del mes | inflación subyacente | revisiones estacionales; no mide energía directa | `technically_valid_fred` | `PCEPI` |
| G03 | Industrial Production | global | Federal Reserve vía FRED | `INDPRO` | mensual | índice 2017=100 | ajustada | index | 1919–actualidad, validada | release G.17; fecha oficial disponible | alta | valor de referencia/promedio mensual | actividad real sensible al ciclo | revisiones frecuentes | `technically_valid_fred` | `IPUTIL` para foco sectorial |
| G04 | Capacity Utilization | global | Federal Reserve vía FRED | `TCU` | mensual | porcentaje | ajustada | rate | 1967–actualidad, validada | release G.17 junto a producción industrial | alta | promedio mensual con bounds 0–100 | presión de capacidad | correlación alta con `INDPRO` | `technically_valid_fred` | utilización manufacturera específica |
| G05 | Nonfarm Payrolls | global | BLS vía FRED | `PAYEMS` | mensual | miles de personas | ajustada | count/stock | 1939–actualidad, validada | Employment Situation; calendario oficial | alta | valor de referencia del mes | mercado laboral central | revisiones de benchmark | `technically_valid_fred` | `UNRATE` |
| G06 | Real GDP | global | BEA vía FRED | `GDPC1` | trimestral | miles de millones USD encadenados 2017 | SAAR | flow average | 1947–actualidad, validada | release GDP con estimaciones sucesivas | alta | promedio trimestral | régimen macro amplio | baja frecuencia y revisiones materiales | `technically_valid_fred` | GDP nominal o GDI |
| G07 | Federal Funds Effective Rate | global | Federal Reserve Bank of New York/FRED | `FEDFUNDS` | mensual | porcentaje | no ajustada | rate | 1954–actualidad, metadata validada | publicación diaria agregada por FRED | alta | promedio mensual | postura monetaria | solapa con yields y pierde dinámica diaria | `alternative` | `GS10` |
| G08 | Unemployment Rate | global | BLS vía FRED | `UNRATE` | mensual | porcentaje | ajustada | rate | 1948–actualidad, metadata validada | Employment Situation | alta | valor de referencia | interpretable y estable | puede ser redundante con payrolls | `alternative` | `PAYEMS` |
| G09 | Advance Retail Sales | global | U.S. Census Bureau vía FRED | `RSAFS` | mensual | millones USD | ajustada | flow sum | 1992–actualidad, metadata validada | calendario Advance Monthly Sales | alta | suma mensual | demanda del consumidor | nominal; revisiones y alcance RSAFS/RSXFS | `alternative` | `PCEPI` o `RSXFS` tras decisión |
| G10 | Treasury 10-Year Constant Maturity | global | Federal Reserve vía FRED | `GS10` | mensual | porcentaje | no ajustada | rate | 1953–actualidad, metadata validada | agregación FRED de datos de mercado | alta | promedio mensual | coste de capital y descuento | no es sorpresa macro; existe versión diaria | `alternative` | `FEDFUNDS` |
| G11 | PCE Price Index | global | BEA vía FRED | `PCEPI` | mensual | índice 2017=100 | ajustada | index | 1959–actualidad, metadata validada | Personal Income and Outlays | alta | valor de referencia | inflación preferida por la Fed | redundante con Core CPI; headline | `alternative` | `CPILFESL` |
| G12 | Housing Starts | global | U.S. Census Bureau/HUD vía FRED | `HOUST` | mensual | miles de unidades SAAR | ajustada | flow rate | 1959–actualidad, metadata validada | New Residential Construction | alta | promedio mensual | sensible a tipos y ciclo | volátil y sujeto a revisión | `alternative` | building permits |

## Candidatos Energy

| candidate_id | Nombre | Grupo | Fuente oficial | Código/endpoint | Frecuencia | Unidad | Ajuste estacional | Tipo económico | Cobertura estimada | Metadata de publicación | Reproducibilidad | Agregación diaria futura | Ventaja | Limitación | Estado propuesto | Posible sustituto |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| E01 | Commercial Crude Stocks Excluding SPR | Energy | EIA Weekly Petroleum Status Report/Open Data | EIA legacy `WCESTUS1`; mapping API v2 `petroleum/stoc` pendiente | semanal | miles de barriles | no ajustada | stock | se espera cobertura completa desde antes de 2009; verificar | calendario WPSR; API no demuestra cada release histórico | media hasta congelar facets | endpoint semanal | shock físico de petróleo | mismo texto usado erróneamente como código FRED | `candidate` | stocks totales de crudo EIA con facets aprobados |
| E02 | U.S. Crude Oil Field Production | Energy | EIA Weekly Petroleum Status Report/Open Data | EIA legacy `WCRFPUS2`; mapping v2 pendiente | semanal | miles de barriles/día | no ajustada | flow average | se espera ≥2009; verificar metadata | calendario WPSR; precisión histórica por documentar | media | promedio semanal | oferta doméstica de crudo | estimaciones semanales revisables | `candidate` | producción mensual EIA |
| E03 | Refinery Utilization | Energy | EIA Weekly Petroleum Status Report/Open Data | EIA legacy `WPULEUS3`; mapping v2 pendiente | semanal | porcentaje | no ajustada | rate | se espera ≥2009; verificar metadata | calendario WPSR | media | promedio semanal, bounds 0–100 | tensión de refino | definición/facets deben congelarse | `alternative` | refinery inputs |
| E04 | Total Gasoline Stocks | Energy | EIA Weekly Petroleum Status Report/Open Data | EIA legacy `WGTSTUS1`; mapping v2 pendiente | semanal | miles de barriles | no ajustada | stock | se espera ≥2009; verificar metadata | calendario WPSR | media | endpoint semanal | demanda/inventario de producto | cambios metodológicos y componentes discontinuados | `alternative` | motor gasoline supplied |
| E05 | Lower 48 Working Natural Gas Storage | Energy | EIA Natural Gas Storage | ruta Open Data Natural Gas → Storage → Weekly; facets pendientes | semanal | billion cubic feet | no ajustada | stock | cobertura histórica extensa esperada; verificar | Weekly Natural Gas Storage Report | media | endpoint semanal | relevante para gas y Utilities | publicación histórica debe modelarse con calendario/lag | `candidate` | working gas por región agregado |
| E06 | U.S. Dry Natural Gas Production | Energy | EIA Natural Gas Monthly/Open Data | ruta Natural Gas → Production; facets US/dry pendientes | mensual | million cubic feet | no ajustada | flow sum/average por confirmar | ≥2009 esperada; verificar | Natural Gas Monthly; lag oficial a congelar | media | suma o promedio mensual según columna | aporta frecuencia mensual Energy | revisiones y ausencia de timestamp histórico por fila | `candidate` | marketed gas production |
| E07 | U.S. Oil and Gas Rig Count | Energy | Baker Hughes | North America Rotary Rig Count archive | semanal | rigs | no ajustada | count/stock | ≥2009 esperada | publicación semanal; archive XLS/CSV | media-baja | endpoint semanal | indicador adelantado de inversión | formato y calendario histórico requieren QA | `alternative` | drilling permits |
| E08 | Final Demand Energy PPI | Energy | BLS vía FRED | `PPIDES` | mensual | índice Nov 2009=100 | ajustada | index | 2009-11–actualidad, metadata validada | PPI News Release | alta | valor de referencia | precio sectorial oficial | no cubre los primeros meses de train y concepto amplio | `alternative` | PPI commodity energy no ajustado |

## Candidatos Utilities

| candidate_id | Nombre | Grupo | Fuente oficial | Código/endpoint | Frecuencia | Unidad | Ajuste estacional | Tipo económico | Cobertura estimada | Metadata de publicación | Reproducibilidad | Agregación diaria futura | Ventaja | Limitación | Estado propuesto | Posible sustituto |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| U01 | U.S. Retail Electricity Sales, All Sectors | Utilities | EIA, Forms EIA-826/861/861M | `/v2/electricity/retail-sales/data/`, `data[]=sales`, facets US/ALL pendientes | mensual | MWh vendidos | no ajustada | flow sum | API documenta datos mensuales; confirmar inicio y huecos | publicación mensual EIA; lag histórico a aprobar | media-alta tras congelar consulta | suma mensual | demanda eléctrica final | revisiones y timestamp histórico no incluido por fila | `candidate` | sales por sectores agregadas |
| U02 | U.S. Average Retail Electricity Price, All Sectors | Utilities | EIA, Forms EIA-826/861/861M | `/v2/electricity/retail-sales/data/`, `data[]=price`, facets US/ALL pendientes | mensual | cents/kWh | no ajustada | price/flow average | API mensual; confirmar cobertura desde 2009 | publicación mensual EIA; lag a aprobar | media-alta | promedio mensual | precio directo del sector | mix sectorial y revisiones | `candidate` | revenue/sales recalculado |
| U03 | Industrial Production: Utilities | Utilities | Federal Reserve vía FRED | `IPUTIL` | mensual | índice 2017=100 | ajustada | index | 1939–actualidad, metadata validada | release G.17 | alta | valor de referencia | actividad específica de utilities | agrega gas y electricidad | `candidate` | `IPG2211A2N` no ajustada |
| U04 | Producer Price Index by Industry: Utilities | Utilities | BLS vía FRED | `PCU221221` | mensual | índice Dec 2003=100 | no ajustada | index | 2003-12–actualidad, metadata validada | PPI News Release | alta | valor de referencia | presión de precios sectorial | estacionalidad no ajustada | `candidate` | `PCU2211102211104` electricidad |
| U05 | Utilities Value Added as Share of GDP | Utilities | BEA vía FRED | `VAPGDPU` | trimestral | porcentaje | no ajustada | ratio | 2005–actualidad, metadata validada | GDP by Industry | alta | valor de referencia trimestral | añade frecuencia trimestral y escala sectorial | ratio, no nivel; revisiones BEA | `candidate` | real GDP Utilities tras aprobar código exacto |
| U06 | Utility-Scale Net Generation | Utilities | EIA, Form EIA-923 | `/v2/electricity/electric-power-operational-data/data/`, columna net generation; facets pendientes | mensual | MWh | no ajustada | flow sum | mensual, cobertura a verificar | publicación EIA-923; lag histórico a aprobar | media | suma mensual | output físico de Utilities | gran dimensionalidad de facets y revisiones | `alternative` | total generation de Electric Power Monthly |
| U07 | U.S. Electric System Demand | Utilities | EIA, Form EIA-930 | `/v2/electricity/rto/region-data/data/`, facets y agregación US pendientes | horaria | MWh | no ajustada | flow average/sum | principalmente 2015–actualidad; insuficiente por confirmar | timestamps operativos explícitos | alta desde inicio de cobertura | suma/peak diario futuro | frecuencia distinta y alta relevancia operativa | cobertura no alcanza todo train y no debe agregarse ahora | `metadata_pending` | retail sales mensual |

## Códigos rechazados como FRED

Estas filas conservan el hallazgo de auditoría. No son candidatos operativos en
FRED ni autorizan usar automáticamente el código homónimo en EIA.

| candidate_id | Nombre | Grupo | Fuente consultada | Código | Frecuencia | Unidad | Ajuste | Tipo | Cobertura | Publicación | Reproducibilidad | Agregación | Ventaja | Limitación | Estado | Posible sustituto |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| R01 | Commercial Crude Stocks Excluding SPR | Energy | FRED | `WCESTUS1` | — | — | — | stock | ninguna | ninguna | nula | endpoint semanal si otra fuente se aprueba | concepto relevante | `fred/series`: no existe | `rejected_as_fred_code` | E01, sujeto a metadata EIA |
| R02 | U.S. Crude Oil Field Production | Energy | FRED | `WCRFPUS2` | — | — | — | flow average | ninguna | ninguna | nula | promedio semanal si otra fuente se aprueba | concepto relevante | `fred/series`: no existe | `rejected_as_fred_code` | E02, sujeto a metadata EIA |
| R03 | Refinery Utilization | Energy | FRED | `WPULEUS3` | — | — | — | rate | ninguna | ninguna | nula | promedio semanal si otra fuente se aprueba | concepto relevante | `fred/series`: no existe | `rejected_as_fred_code` | E03, sujeto a metadata EIA |
| R04 | Total Gasoline Stocks | Energy | FRED | `WGTSTUS1` | — | — | — | stock | ninguna | ninguna | nula | endpoint semanal si otra fuente se aprueba | concepto relevante | `fred/series`: no existe | `rejected_as_fred_code` | E04, sujeto a metadata EIA |

## Fuentes oficiales de metadata revisadas

- FRED `fred/series` y `fred/series/search`;
- FRED series pages y release calendars;
- EIA API v2 Technical Documentation;
- EIA Open Data Browser: Petroleum Stocks;
- EIA Open Data Browser: Electricity Retail Sales;
- EIA Open Data Browser: Electric Power Operational Data;
- EIA Open Data Browser: EIA-930/RTO;
- Baker Hughes North America Rotary Rig Count.

## PROPOSAL — NOT FROZEN

Distribución preliminar para someter a revisión:

| Grupo | Cantidad | IDs propuestos |
|---|---:|---|
| global | 6 | G01, G02, G03, G04, G05, G06 |
| Energy | 4 | E01, E02, E05, E06 |
| Utilities | 5 | U01, U02, U03, U04, U05 |
| **Total** | **15** | **pendiente de aprobación humana** |

Razonamiento:

- conserva los seis códigos globales ya validados;
- combina Energy semanal y mensual;
- combina Utilities mensual y trimestral;
- evita depender de los cuatro códigos FRED inexistentes;
- reserva EIA para magnitudes físicas y FRED/BEA/BLS para índices y actividad;
- mantiene alternativas explícitas sin activarlas.

Esta propuesta no congela la lista. Antes de aprobarla hay que verificar en
metadata EIA los endpoints, facets, unidades, cobertura desde 2009, lag de
publicación y reproducibilidad de E01, E02, E05, E06, U01 y U02.
