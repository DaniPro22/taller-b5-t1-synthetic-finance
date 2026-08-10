# Historia de descubrimiento y selección de datos

Este documento conserva la evidencia que condujo a los registries congelados.
Es historia de investigación: las fuentes vigentes son los ADR Accepted, los
YAML ejecutables, [DATA_PIPELINE](../DATA_PIPELINE.md) y
[DATASET_REGISTRY](../DATASET_REGISTRY.md).

## Descubrimiento SEC y corrección de la fuente

La primera inspección encontró un Parquet legado de 3.181×24 y lo confundió con
la interfaz fundamental certificada. La corrección de Fase 0 dejó estas reglas:

- usar rutas declaradas en `configs/data_sources/sec_fundamentals.yaml`;
- leer Parquet y JSON en modo read-only;
- no elegir archivos por heurística ni usar DuckDB como fuente primaria;
- no copiar la caché SEC ni datos completos al repositorio;
- resolver secretos y raíces mediante entorno.

### Historical certified discovery snapshot

Este snapshot reproduce la certificación de descubrimiento, no redefine el
registry vigente. Los seis artefactos obligatorios del scope
`energy_utilities_sec_fmp_validation_2000_2026` fueron:

| Artefacto | Bytes | SHA-256 | Evidencia certificada |
|---|---:|---|---|
| `fundamental_features_event_pit.parquet` | 6.291.155 | `AC3FAF67AB971AAB49C44C3251B7E044E62F86579B34AF54E6DB1D7BDCAE1EE4` | 3.533×137; 70 tickers; 73 CIK |
| `model_feature_contract.json` | 10.180 | `DC3F112EA440F4F2CECA27D9E7A41836FFA6253BDB0DCCCF26C83DFAAD980CE6` | 95 features trainable, únicas y presentes |
| `model_eligible_universe_pit.parquet` | 16.515 | `2C71AA7E55BB85A9E3713FE96C1BE40A24BE8C1A0C7BF4A8FC25E9D0A020EFE6` | 81×19; 81 elegibles; 71 tickers; 76 CIK |
| `universe_membership_pit.parquet` | 39.008 | `D1E0608B88F77216116DEE51F01AB4FC8BF62CD762C29230D20E4F86C7D3366E` | 145×30; 145 intervalos; 133 tickers; 136 CIK |
| `model_interface_validation_report.json` | 1.796 | `808430DC2887928A3E748EE9609EFC43ADF40173E1D7FDD076B05ECE19AA2510` | `PASS_WITH_WARNINGS`; `ELIGIBLE_WITH_WARNINGS` |
| `final_certification_report.json` | 42.571 | `63531D66FE40A27C76791E09D42C62D1898578B21F7E6E7106BE93F4F25F7A61` | `CERTIFIED`; cero bloqueos |

La interfaz tuvo `n_errors=0`, `n_warnings=19` y cobertura general
`0.6989256574656346`. Su disponibilidad fue
2009-05-07T15:18:40Z–2026-01-23T21:01:25Z y su `period_end`,
2009-03-31–2025-12-31. Sus 3.533 eventos se repartían en 1.838 Energy y
1.695 Utilities. La allowlist de 95 campos incluía 3 staleness generales, 15
magnitudes quarterly, 15 edades quarterly, 6 magnitudes TTM, 6 edades TTM, 25
ratios/growth y 25 edades.

El universo elegible tenía 48 filas Energy y 33 Utilities, con `valid_from`
2000-01-03–2025-03-24 y `valid_to` 2001-08-29–2026-01-30. La membresía tenía
85 intervalos Energy y 60 Utilities, con `valid_from` 2000-01-03–2025-03-24 y
`valid_to` 2000-01-28–2025-07-17.

Tablas auxiliares certificadas, no interfaz predictiva:

| Artefacto auxiliar | Shape | SHA-256 histórico |
|---|---:|---|
| `fundamentals_quarterly_pit.parquet` | 75.408×39 | `0653C67D9003F8873CA18C034A6A39FB81231D19D5C2B9F0C4D157087B5D43D4` |
| `fundamentals_ttm_pit.parquet` | 50.819×22 | `78BF801F1168029018435186ADA455B7E290557A4DB444819FA52E8EB5AFF773` |
| `fundamental_ratios_pit.parquet` | 17.666×61 | `1D2B03652C6FFD79C2AC8CBE5598D974DADBAF2B249EAAF396CFC9E869BCFE48` |
| `fundamental_restatements.parquet` | 31.640×26 | `DEC26181340ED7AF65BB9E4DFD17D41274E0ADC43728319A02E583572AA9C7CE` |
| `features_fundamental_by_filing.parquet` | 4.324×35 | `4EEDA5680FBFF2F0444EE041337A898FEF140348B9F0C8FD5062ECA9683E0319` |

La disponibilidad observada abarcaba 2009-05-07T15:18:40Z–
2026-01-23T21:01:25Z. La interfaz diferenciaba magnitudes quarterly, TTM,
ratios, staleness y lineage. El contrato, no los patrones de nombres, definía
la allowlist.

El artefacto legado 3.181×24 pertenecía a otra raíz, no contenía
`available_at_ts` UTC ni `event_sequence` y no estaba respaldado por la
allowlist. Su SHA histórico era
`44ADB78C2AA17B21315705F9F8567BEE86F238A0E1A0F0F910B2D451598716DD`;
quedó excluido. Una tabla auxiliar certificada de 4.324×35 tampoco reemplazaba
la interfaz model-ready. DuckDB quedó como vista opcional y regenerable porque
podía contener rutas absolutas antiguas.

Estas verificaciones fueron read-only y compararon hashes y mtimes de doce
artefactos: `SOURCE_FILES_UNCHANGED=12/12`. Los materiales docentes locales no
se versionaron por carecer de autorización/licencia de redistribución.

## Exploración y selección macro

Se evaluaron 31 candidatos por relevancia financiera, cobertura desde 2009,
continuidad, semántica, disponibilidad, reproducibilidad, redundancia y futura
agregación. FRED y EIA API v2 fueron fuentes primarias; Baker Hughes se mantuvo
como alternativa para rig count.

La auditoría de EIA comprobó jerarquía, dataset, hoja `/data/`, campo, facets,
unidades, muestras y cobertura. El adapter debía paginar hasta
`response.total`, deduplicar por periodo/facets y no registrar `EIA_API_KEY`.

### Selección final 5/5/5

| Grupo | ID | Serie y fuente | Frecuencia | Semántica / limitación principal |
|---|---|---|---|---|
| Global | G01 | Initial Claims, FRED `ICSA` | semanal | count; revisable |
| Global | G02 | Core CPI, `CPILFESL` | mensual | index; revisiones estacionales |
| Global | G03 | Industrial Production, `INDPRO` | mensual | index; revisable |
| Global | G05 | Nonfarm Payrolls, `PAYEMS` | mensual | count; benchmark revisions |
| Global | G06 | Real GDP, `GDPC1` | trimestral | flow average; múltiples estimaciones |
| Energy | E01 | Crude stocks ex SPR/lease, EIA `WCESTUS1` | semanal | stock; historia backcasted |
| Energy | E02 | Crude field production, EIA `WCRFPUS2` | semanal | flow average; estimada |
| Energy | E05 | Lower 48 gas storage, EIA | semanal | stock; empieza 2010-01-01 |
| Energy | E06 | Dry gas production, EIA `N9070US2` | mensual | flow sum; revisable |
| Energy | E08 | Final Demand Energy PPI, `PPIDES` | mensual | index; empieza 2009-11 |
| Utilities | U01 | Retail electricity sales, EIA | mensual | flow sum; meses de facturación |
| Utilities | U02 | Average retail electricity price, EIA | mensual | average revenue/kWh, no tarifa |
| Utilities | U03 | Industrial Production Utilities, `IPUTIL` | mensual | index; electricidad y gas |
| Utilities | U05 | Utilities value added share GDP, `VAPGDPU` | trimestral | ratio revisable |
| Utilities | U06 | Utility-scale net generation, EIA | mensual | flow sum; excluye parte behind-the-meter |

La selección evitó la colinealidad `INDPRO`/`TCU`, equilibró frecuencias y
sectores y sustituyó Utilities PPI por generación física. EIA-930 daily demand
quedó fuera por comenzar en 2019, demasiado tarde para train.

### Alternativas y rechazos relevantes

- `TCU`, `UNRATE`, `WPULEUS3`, `WGTSTUS1` y `PCU221221` quedaron como
  suplentes validados.
- `FEDFUNDS` y `GS10` se descartaron como macro porque podían ser anchors de
  mercado más frecuentes.
- `PCEPI`, retail sales y housing starts perdieron prioridad por redundancia o
  menor foco sectorial.
- `WCESTUS1`, `WCRFPUS2`, `WPULEUS3` y `WGTSTUS1` no eran códigos FRED
  válidos; en EIA son valores del facet `series`, no endpoints independientes.
- Rig count tenía relevancia, pero menor reproducibilidad de formato y
  calendario histórico.

Riesgos aceptados: huecos iniciales de E05/E08, lags inferidos para EIA,
revisiones y backcast de lease stocks. La política final
`release_aware_latest_vintage` conserva disponibilidad, pero no reconstruye
todos los first-release vintages; no es PIT macro histórico estricto.

La decisión final está en [ADR 0003](../DECISIONS/0003-macro-scope-realignment.md)
y `configs/data/macro_mvp.yaml`.

## Auditoría y selección fundamental

La unidad expandida de auditoría fue evento-feature. La clave que preserva
versiones quedó fijada como:

```text
(ticker, cik, feature_id, period_end, available_at_ts, accession_number)
```

Se observaron 43.614 eventos-feature: 39.195 primeras publicaciones, 4.419
versiones posteriores, 24 restatements con cambio de valor, 223 componentes
de amendments, 32.950 eventos-feature de 10-Q y 10.664 de 10-K. No se
deduplicó por `period_end`.

El ranking usó solo train: combinación 70/30 para features y
55/15/15/10/5 para empresas. Sus fórmulas históricas exactas fueron:

```text
feature_score = 100 × (
  0,70 × cobertura de eventos train
  + 0,30 × cobertura de ticker/CIK train
)

company_score = 100 × (
  0,55 × cobertura media de features
  + 0,15 × cobertura temporal
  + 0,15 × densidad trimestral de filings
  + 0,10 × fiabilidad certificada
  + 0,05 × presencia de 10-Q y 10-K
)
```

La elegibilidad exigía identidad ticker/CIK continua y membresía solapada con
train. Validation/test se usaron posteriormente solo como gate de existencia
de eventos, no para recalcular scores ni medir rendimiento.

### Scoring fundamental y features candidatas

| Candidata | Eventos train | Pares ticker/CIK train | Restatements |
|---|---:|---:|---:|
| assets | 100,0% | 100,0% | 0 |
| liabilities | 42,9% | 43,9% | 0 |
| equity | 99,3% | 100,0% | 2 |
| cash | 98,5% | 98,5% | 0 |
| long-term debt | 75,2% | 80,3% | 1 |
| current assets | 100,0% | 100,0% | 0 |
| current liabilities | 99,9% | 100,0% | 0 |
| revenue | 85,6% | 93,9% | 5 |
| net income | 97,1% | 100,0% | 4 |
| operating cash flow | 96,8% | 98,5% | 0 |
| capex | 87,8% | 92,4% | 1 |
| free cash flow | 85,8% | 89,4% | 7 |
| operating income | 74,4% | 80,3% | 4 |
| inventories | 73,4% | 74,2% | 0 |

### Ranking train-only y gate posterior

| Sector | Ticker | CIK | Rank | Score | Eventos train | Cobertura 10 | Val/Test eventos |
|---|---|---|---:|---:|---:|---:|---:|
| Energy | CVX | `0000093410` | 1 | 99,77 | 39 | 100,0% | 12/17 |
| Energy | DVN | `0001090012` | 2 | 98,80 | 38 | 98,9% | 12/16 |
| Energy | OXY | `0000797468` | 3 | 98,80 | 38 | 98,9% | 12/17 |
| Energy | CTRA | `0000858470` | 4 | 98,78 | 38 | 98,9% | 12/16 |
| Energy | NOV | `0001021860` | 5 | 98,75 | 38 | 98,9% | 11/0 |
| Energy | HP | `0000046765` | 6 | 98,26 | 35 | 100,0% | 6/0 |
| Energy | OKE | `0001039684` | 7 | 98,22 | 36 | 100,0% | 12/16 |
| Energy | HAL | `0000045012` | 8 | 97,66 | 37 | 97,6% | 12/16 |
| Utilities | CNP | `0001130310` | 1 | 98,81 | 38 | 98,9% | 12/17 |
| Utilities | D | `0000715957` | 2 | 98,81 | 38 | 98,9% | 12/16 |
| Utilities | PCG | `0001004980` | 3 | 98,80 | 38 | 98,9% | 0/13 |
| Utilities | PEG | `0000788784` | 4 | 98,79 | 38 | 98,9% | 12/16 |
| Utilities | AEE | `0001002910` | 5 | 98,77 | 38 | 98,9% | 12/16 |
| Utilities | EIX | `0000827052` | 6 | 98,77 | 38 | 98,9% | 13/16 |
| Utilities | AEP | `0000004904` | 7 | 98,76 | 38 | 98,9% | 12/16 |

El extracto conserva las empresas seleccionadas y las tres alternativas que
activaron el gate posterior. OKE y HAL sustituyeron a NOV y HP, sin test; AEP
sustituyó a PCG, sin validation. El ranking histórico completo permanece
recuperable en Git.

### Universo final

| Sector | Empresas |
|---|---|
| Energy | CVX, DVN, OXY, CTRA, OKE, HAL |
| Utilities | CNP, D, PEG, AEE, EIX, AEP |

OKE y HAL sustituyeron a NOV y HP, sin eventos en test; AEP sustituyó a PCG,
sin eventos en validation. El universo fijo facilita comparabilidad, pero
introduce sesgo de supervivencia y no representa históricamente todo el sector.

### Magnitudes finales

| Tipo | Features |
|---|---|
| Stocks | assets, equity, cash, long_term_debt, current_assets, current_liabilities |
| Flujos | revenue, net_income, operating_cash_flow, capex |

Total liabilities se excluyó por cobertura train de 42,9 %. Free cash flow no
es fuente independiente; puede derivarse. No se mezclan quarterly con TTM,
annual, YTD o ratios. Capex conserva el signo; la auditoría histórica encontró
36 importes negativos en la historia completa y prohibió normalizarlos mediante
valor absoluto.

Las fórmulas, scores y rankings anteriores son evidencia del proceso de
selección, no contratos activos. La selección vigente la fijan el ADR y
`configs/data/fundamentals_pilot.yaml`.

Identidades de la certificación histórica del piloto: registry
`b812a589e3b31b98e9264416f89d82fdf82a909304f858e1eeac5c4a86fc0916`;
Parquet Energy
`679bf4e5a1ef037bb946bb87dc369c5e848c2b4860e17c71c025cd59d329f343`;
Parquet Utilities
`53a24cbb7295ee908038e007faa940a7c68f3494e7fdca23ca10669288a7e982`;
quality report
`9f3fef8fd65bdaf17f19996e857fe1c543e2c452f7564fbe56c0b8a76800a34b`;
manifest
`7c9720509823c231b52bdec046aa7577b5ae4b44e24f855a48e788e24dfcab1e`;
y muestra pública
`0035099d25537a2aae968b9e46bc588589b35a06093d1b6c486a98931b4547f0`.
Son provenance de aquella certificación; las identidades vigentes se consultan
en el registry actual.

Las repeticiones idénticas de un estado PIT podían colapsarse solo por la clave
completa. Amendments, restatements, conceptos XBRL y accessions se conservan en
lineage. Las decisiones ejecutables están en
`configs/data/fundamentals_pilot.yaml`.

## Selección de mercado y targets

Tiingo End-of-Day fue seleccionado tras auditar metadata y muestras para las
12 empresas, XLE, XLU y SPY. Se comprobaron `open/high/low/close`, volumen,
campos ajustados, `divCash` y `splitFactor`. Los precios ajustados incorporan
splits y dividendos; `divCash` no se suma otra vez.

La descarga certificada produjo 4.039 sesiones por símbolo y 60.585 filas
entre 2010-01-04 y 2026-01-23, sin gaps, duplicados ni precios no positivos.
XNYS y XNAS coincidieron en esas 4.039 sesiones para el universo auditado, pero
no se generalizó su equivalencia. Se registraron 34 cierres tempranos.

CTRA mantiene el CIK de Cabot Oil & Gas. Tiingo ofrece continuidad bajo CTRA;
el símbolo COG actual identifica otra entidad y no debe concatenarse. AEP cotiza
en NASDAQ y se integra en el scope operativo documentado sin renombrar XNAS a
XNYS.

Los términos de Tiingo permiten el uso interno asumido por el proyecto, no la
redistribución automática de históricos. Un segundo request recibió HTTP 429,
lo que justificó timeout, retries acotados, backoff y manifests por snapshot.
Las claves se envían en header y nunca se incluyen en URLs o lineage.

Los targets aprobados fueron:

```text
r[t+j] = log(adjClose[t+j] / adjClose[t+j-1])
RV20[t] = sqrt((252 / 20) * sum(r[t+j]^2, j=1..20))
return20[t] = adjClose[t+20] / adjClose[t] - 1
```

Un target se invalida ante horizonte incompleto, cruce de split, sesión ausente
o precio no positivo. No se compactan las próximas filas disponibles para
ocultar gaps. La decisión final está en
[ADR 0004](../DECISIONS/0004-market-source-and-targets.md) y los configs de
mercado/targets.

La certificación histórica identificó 972 acciones corporativas con SHA
`a3d3181be0d6126dc8cd8fc76e88b97ca9156554b32243378a9a170fcd6d577c`,
quality report
`059d64dd44a241dcaea5a6d2ccb72159fecb0f3a02b9776bf74f667a2113d62b`
y manifest
`38c82eb5c3bd12dcbca36bc4bf9519eb4acedadd9b6fad3fd630ef065303f2c7`.
Estos hashes documentan provenance histórica, no sustituyen el registry.

## Trazabilidad

- PR #8 consolidó el panel original posterior a estas selecciones.
- Los hashes y shapes certificados se mantienen en
  [DATASET_REGISTRY](../DATASET_REGISTRY.md).
- La semántica actual de ingesta y joins está en
  [DATA_PIPELINE](../DATA_PIPELINE.md).
- Las propuestas originales, prompts y comandos temporales son recuperables en
  Git history anterior a la PR de consolidación.
