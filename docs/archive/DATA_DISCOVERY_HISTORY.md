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

Los seis artefactos obligatorios del scope
`energy_utilities_sec_fmp_validation_2000_2026` fueron encontrados:

| Artefacto | Evidencia histórica |
|---|---|
| Interfaz `fundamental_features_event_pit.parquet` | 3.533×137; 70 tickers y 73 CIK |
| `model_feature_contract.json` | 95 features trainable, únicas y presentes |
| Universo elegible PIT | 81×19 |
| Membresía histórica PIT | 145×30; 133 tickers históricos |
| Quality model-ready | `ELIGIBLE_WITH_WARNINGS`, cero errores |
| Certificación final | `CERTIFIED` |

La disponibilidad observada abarcaba 2009-05-07T15:18:40Z–
2026-01-23T21:01:25Z. La interfaz diferenciaba magnitudes quarterly, TTM,
ratios, staleness y lineage. El contrato, no los patrones de nombres, definía
la allowlist.

El artefacto legado 3.181×24 pertenecía a otra raíz, no contenía
`available_at_ts` UTC ni `event_sequence` y no estaba respaldado por la
allowlist. Quedó excluido. Una tabla auxiliar certificada de 4.324×35 tampoco
reemplazaba la interfaz model-ready. DuckDB quedó como vista opcional y
regenerable porque podía contener rutas absolutas antiguas.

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
versiones posteriores, 24 restatements con cambio de valor y 223 componentes
de amendments. No se deduplicó por `period_end`.

El ranking usó solo train. El score de empresa combinó cobertura de diez
magnitudes, cobertura temporal, densidad de filings, fiabilidad certificada y
presencia de 10-Q/10-K. Validation/test se usaron posteriormente solo como gate
de existencia de eventos, no para recalcular scores ni medir rendimiento.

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
negativos reales y prohibió normalizarlos mediante valor absoluto.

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

## Trazabilidad

- PR #8 consolidó el panel original posterior a estas selecciones.
- Los hashes y shapes certificados se mantienen en
  [DATASET_REGISTRY](../DATASET_REGISTRY.md).
- La semántica actual de ingesta y joins está en
  [DATA_PIPELINE](../DATA_PIPELINE.md).
- Las propuestas originales, prompts y comandos temporales son recuperables en
  Git history anterior a la PR de consolidación.

