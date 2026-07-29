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
| E01 | Commercial Crude Stocks Excluding SPR, Including Lease Stock | Energy | EIA Weekly Petroleum Status Report/Open Data | EIA series `W_EPC0_SAX_NUS_MBBL`; API v2 `/v2/seriesid/W_EPC0_SAX_NUS_MBBL` | semanal | miles de barriles | no ajustada | stock | 1982-08–actualidad, metadata web oficial | calendario WPSR; normalmente miércoles 10:30 ET | alta con API key | endpoint semanal | shock físico de petróleo | el código FRED homónimo era incorrecto | `recommended_finalist` | E04 |
| E02 | U.S. Field Production of Crude Oil | Energy | EIA Weekly Petroleum Status Report/Open Data | EIA series `WCRFPUS2`; API v2 `/v2/seriesid/WCRFPUS2` | semanal | miles de barriles/día | no ajustada | flow average | 1983-01–actualidad, metadata web oficial | calendario WPSR; normalmente miércoles 10:30 ET | alta con API key | promedio semanal | oferta doméstica de crudo | estimación semanal revisable | `recommended_finalist` | E06 |
| E03 | Refinery Utilization | Energy | EIA Weekly Petroleum Status Report/Open Data | EIA legacy `WPULEUS3`; mapping v2 pendiente | semanal | porcentaje | no ajustada | rate | se espera ≥2009; verificar metadata | calendario WPSR | media | promedio semanal, bounds 0–100 | tensión de refino | definición/facets deben congelarse | `alternative` | refinery inputs |
| E04 | Total Gasoline Stocks | Energy | EIA Weekly Petroleum Status Report/Open Data | EIA legacy `WGTSTUS1`; mapping v2 pendiente | semanal | miles de barriles | no ajustada | stock | se espera ≥2009; verificar metadata | calendario WPSR | media | endpoint semanal | demanda/inventario de producto | cambios metodológicos y componentes discontinuados | `alternative` | motor gasoline supplied |
| E05 | Lower 48 Working Natural Gas in Underground Storage | Energy | EIA Weekly Natural Gas Storage Report | API v2 `/v2/natural-gas/stor/wkly/data/`, facets Lower 48/working gas | semanal | billion cubic feet | no ajustada | stock | 1994–actualidad, metadata oficial | jueves 10:30 ET salvo festivos | alta con API key | endpoint semanal | relevante para gas y Utilities | calendario histórico de releases no viene por observación | `recommended_finalist` | agregado de regiones EIA |
| E06 | U.S. Dry Natural Gas Production | Energy | EIA Natural Gas Monthly | API v2 `/v2/natural-gas/prod/sum/data/`, facets U.S./dry production | mensual | million cubic feet | no ajustada | flow sum | 1973–actualidad; serie mensual oficial | Natural Gas Monthly, con dato preliminar y revisiones | alta con API key | suma mensual | aporta oferta de gas a frecuencia mensual | lag/revisiones deben declararse | `recommended_finalist` | E02 |
| E07 | U.S. Oil and Gas Rig Count | Energy | Baker Hughes | North America Rotary Rig Count archive | semanal | rigs | no ajustada | count/stock | ≥2009 esperada | publicación semanal; archive XLS/CSV | media-baja | endpoint semanal | indicador adelantado de inversión | formato y calendario histórico requieren QA | `alternative` | drilling permits |
| E08 | PPI: Final Demand Energy | Energy | BLS vía FRED | `PPIDES` | mensual | índice Nov 2009=100 | ajustada | index | 2009-11–actualidad, metadata y muestra live validadas | PPI News Release | alta | valor de referencia | precio sectorial oficial | faltan seis meses al inicio del train | `recommended_finalist` | E03 |

## Candidatos Utilities

| candidate_id | Nombre | Grupo | Fuente oficial | Código/endpoint | Frecuencia | Unidad | Ajuste estacional | Tipo económico | Cobertura estimada | Metadata de publicación | Reproducibilidad | Agregación diaria futura | Ventaja | Limitación | Estado propuesto | Posible sustituto |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| U01 | U.S. Retail Electricity Sales, All Sectors | Utilities | EIA, Forms EIA-826/861/861M | `/v2/electricity/retail-sales/data/`, `data[]=sales`, `facets[stateid][]=US`, `facets[sectorid][]=ALL` | mensual | million kWh | no ajustada | flow sum | 2001–actualidad en API mensual; cubre 2009 | Electric Power Monthly; publicación revisable | alta con API key | suma mensual | demanda eléctrica final | meses de facturación no coinciden exactamente con mes civil | `recommended_finalist` | U06 |
| U02 | U.S. Average Retail Electricity Price, All Sectors | Utilities | EIA, Forms EIA-826/861/861M | `/v2/electricity/retail-sales/data/`, `data[]=price`, `facets[stateid][]=US`, `facets[sectorid][]=ALL` | mensual | cents/kWh | no ajustada | price | 2001–actualidad en API mensual; cubre 2009 | Electric Power Monthly; publicación revisable | alta con API key | promedio mensual | precio sectorial interpretable | es ingreso medio/kWh calculado, no tarifa observada | `recommended_finalist` | U04 |
| U03 | Industrial Production: Utilities: Electric and Gas Utilities | Utilities | Federal Reserve vía FRED | `IPUTIL` | mensual | índice 2017=100 | ajustada | index | 1939–actualidad, metadata y muestra live validadas | release G.17 | alta | valor de referencia | actividad específica de Utilities | agrega electricidad y gas | `recommended_finalist` | U06 |
| U04 | PPI by Industry: Utilities | Utilities | BLS vía FRED | `PCU221221` | mensual | índice Dec 2003=100 | no ajustada | index | 2003-12–actualidad, metadata y muestra live validadas | PPI News Release | alta | valor de referencia | presión de precios sectorial | no ajustada y parcialmente redundante con U02 | `recommended_finalist` | `PCU2211102211104` |
| U05 | Value Added by Industry: Utilities as a Percentage of GDP | Utilities | BEA vía FRED | `VAPGDPU` | trimestral | porcentaje | no ajustada | ratio | 2005–actualidad, metadata y muestra live validadas | GDP by Industry | alta | valor de referencia trimestral | añade frecuencia trimestral y escala sectorial | ratio revisable, no nivel | `recommended_finalist` | U06 |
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

## Resultado de auditoría de las 31 candidatas

Las fechas finales son las devueltas el 2026-07-29 por metadata live cuando
FRED era la fuente. En EIA se indica la cobertura publicada por sus páginas y
catálogos oficiales. `API 403` significa que la ruta existe, pero la muestra
estructurada quedó bloqueada porque no había `EIA_API_KEY`; no es evidencia de
que la serie no exista.

| ID | Código/dataset verificado | Inicio–fin | Prueba mínima | Continuidad/publicación | Riesgo | Recomendación |
|---|---|---|---|---|---|---|
| G01 | FRED `ICSA` | 1967-01-07–2026-07-18 | 200; 5/5 numéricas | semanal ETA; revisable | bajo | incluir |
| G02 | FRED `CPILFESL` | 1957-01-01–2026-06-01 | 200; 5/5 | release CPI | bajo | incluir |
| G03 | FRED `INDPRO` | 1919-01-01–2026-06-01 | 200; 5/5 | G.17; revisiones | bajo | incluir |
| G04 | FRED `TCU` | 1967-01-01–2026-06-01 | 200; 5/5 | G.17 | bajo | suplente: redundante G03 |
| G05 | FRED `PAYEMS` | 1939-01-01–2026-06-01 | 200; 5/5 | Employment Situation | bajo | incluir |
| G06 | FRED `GDPC1` | 1947-01-01–2026-01-01 | 200; 5/5 | GDP, múltiples estimaciones | medio | incluir |
| G07 | FRED `FEDFUNDS` | 1954-07-01–2026-06-01 | 200; 5/5 | agregado de dato diario | bajo | excluir: anchor diario |
| G08 | FRED `UNRATE` | 1948-01-01–2026-06-01 | 200; 5/5 | Employment Situation | bajo | suplente G05 |
| G09 | FRED `RSAFS` | 1992-01-01–2026-06-01 | 200; 5/5 | advance retail sales | bajo | excluir: menor foco |
| G10 | FRED `GS10` | 1953-04-01–2026-06-01 | 200; 5/5 | agregado de mercado | bajo | excluir: anchor diario |
| G11 | FRED `PCEPI` | 1959-01-01–2026-05-01 | 200; 5/5 | Personal Income and Outlays | bajo | excluir: redundante G02 |
| G12 | FRED `HOUST` | 1959-01-01–2026-06-01 | 200; 5/5 | New Residential Construction | medio | excluir: menor foco |
| E01 | EIA `W_EPC0_SAX_NUS_MBBL` | 1982-08–2026 | web 200; API 403/0 | WPSR | medio | incluir condicionado |
| E02 | EIA `WCRFPUS2` | 1983-01–2026 | web 200; API 403/0 | WPSR; estimado | medio | incluir condicionado |
| E03 | EIA `WPULEUS3` | 1990–2026 | web 200; API 403/0 | WPSR | medio | suplente |
| E04 | EIA `WGTSTUS1` | 1990–2026 | web 200; API 403/0 | WPSR | medio | suplente |
| E05 | EIA weekly storage | 1994–2026 | web 200; API 403/0 | jueves 10:30 ET | medio | incluir condicionado |
| E06 | EIA dry production | 1973–2026 | web 200; API 403/0 | NGM; revisable | medio | incluir condicionado |
| E07 | Baker Hughes rig count | 2000–2026 | web 200; XLS sin muestra persistida | viernes 12:00 CT | medio-alto | suplente |
| E08 | FRED `PPIDES` | 2009-11-01–2026-06-01 | 200; 5/5 | release PPI | medio | incluir; aceptar hueco |
| U01 | EIA retail sales `sales` | 2001–2026 aprox. | metadata web 200; API 403/0 | EPM; revisable | medio | incluir condicionado |
| U02 | EIA retail sales `price` | 2001–2026 aprox. | metadata web 200; API 403/0 | EPM; proxy ingreso/kWh | medio | incluir condicionado |
| U03 | FRED `IPUTIL` | 1939-01-01–2026-06-01 | 200; 5/5 | G.17 | bajo | incluir |
| U04 | FRED `PCU221221` | 2003-12-01–2026-06-01 | 200; 5/5 | release PPI | bajo | incluir |
| U05 | FRED `VAPGDPU` | 2005-01-01–2026-01-01 | 200; 5/5 | GDP by Industry | medio | incluir |
| U06 | EIA-923 operational data | ≥2001, mensual | metadata web 200; API 403/0 | EPM/EIA-923 | medio-alto | suplente |
| U07 | EIA-930 region data | ≈2015–2026 | metadata web 200; API 403/0 | operativo horario | alto: train incompleto | excluir |
| R01 | FRED `WCESTUS1` | ninguna | 400; 0 | no existe | bloqueante en FRED | rechazado como FRED |
| R02 | FRED `WCRFPUS2` | ninguna | 400; 0 | no existe | bloqueante en FRED | rechazado como FRED |
| R03 | FRED `WPULEUS3` | ninguna | 400; 0 | no existe | bloqueante en FRED | rechazado como FRED |
| R04 | FRED `WGTSTUS1` | ninguna | 400; 0 | no existe | bloqueante en FRED | rechazado como FRED |

## PROPOSAL — NOT FROZEN

Distribución preliminar para someter a revisión:

| Grupo | Cantidad | IDs propuestos |
|---|---:|---|
| global | 5 | G01, G02, G03, G05, G06 |
| Energy | 5 | E01, E02, E05, E06, E08 |
| Utilities | 5 | U01, U02, U03, U04, U05 |
| **Total** | **15** | **pendiente de aprobación humana** |

Razonamiento:

- evita el solape entre `INDPRO` y `TCU`;
- combina Energy semanal y mensual;
- combina Utilities mensual y trimestral;
- equilibra los tres grupos en 5/5/5;
- evita depender de los cuatro códigos FRED inexistentes;
- reserva EIA para magnitudes físicas y FRED/BEA/BLS para índices y actividad;
- mantiene alternativas explícitas sin activarlas.

Esta propuesta no congela la lista. Antes de aprobarla hay que verificar en
metadata EIA los endpoints, facets, unidades, cobertura desde 2009, lag de
publicación y reproducibilidad de E01, E02, E05, E06, U01 y U02. La auditoría
de la API quedó bloqueada por ausencia de `EIA_API_KEY`, sin modificar `.env`.
