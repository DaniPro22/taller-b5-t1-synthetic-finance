# Pipeline común de datos

Este documento explica el recorrido de datos. No redefine valores ejecutables:
prevalecen ADR Accepted, configs, schemas y manifests certificados. Shapes y
hashes vigentes se consultan en [DATASET_REGISTRY](DATASET_REGISTRY.md).

```text
fuentes raw/read-only
  → disponibilidad y normalización PIT
  → macro + fundamentales + mercado + targets
  → panel original as-of
  → panel model-ready
```

## Autoridades

| Capa | Autoridad ejecutable |
|---|---|
| Macro | `configs/data/macro_mvp.yaml` |
| Fundamentales | `configs/data/fundamentals_pilot.yaml` y config SEC |
| Mercado | `configs/data/market_universe.yaml` y config de targets |
| Panel original | `configs/data/panel_original.yaml` |
| Model-ready | `configs/data/panel_transforms.yaml` |
| Splits | `configs/splits/default.yaml` |

La metodología y motivación están en [METHODOLOGY](METHODOLOGY.md); la historia
de selección está en [DATA_DISCOVERY_HISTORY](archive/DATA_DISCOVERY_HISTORY.md).

## Alcance congelado

- periodo: 2010-01-01–2026-01-23;
- 12 empresas: seis Energy y seis Utilities;
- 15 variables macro: cinco globales, cinco Energy y cinco Utilities;
- diez magnitudes fundamentales trimestrales;
- mercado: 12 empresas, XLE, XLU y SPY;
- targets: RV20 y retorno total futuro a 20 sesiones.

Los datos completos y la caché SEC son locales, read-only cuando corresponde e
ignorados por Git. Las muestras públicas pequeñas y manifests sin secretos sí
pueden versionarse.

## Macro nativo

El registry contiene exactamente 15 entradas: cuatro semanales, nueve
mensuales y dos trimestrales. FRED y EIA conservan frecuencia nativa; esta capa
no interpola ni materializa estados diarios.

| Grupo | Variables |
|---|---|
| Global | Initial Claims, Core CPI, Industrial Production, Nonfarm Payrolls, Real GDP |
| Energy | crude stocks ex SPR/lease, crude production, gas storage, dry gas production, Energy PPI |
| Utilities | electricity sales, average retail price, IP Utilities, value-added share GDP, net generation |

FRED valida códigos y trata `.` como missing. EIA valida endpoint, campo,
frecuencia y facets, pagina hasta `response.total` y rechaza duplicados. Las
claves nunca se registran.

La disponibilidad usa un lag conservador desde `reference_end`, al final del
día `America/New_York`, almacenado en UTC. Filas posteriores al cutoff quedan
fuera.

La política `release_aware_latest_vintage` respeta la disponibilidad usada por
el pipeline, pero el historial descargado puede incorporar revisiones ya
conocidas. No es una reconstrucción completa de first-release vintages ni PIT
macro histórico estricto. El soporte ALFRED más completo es opcional, no un gate
del producto común.

Comando autorizado para regeneración live:

```bash
python -m synthfinance.cli build-macro-mvp
```

## Fundamentales SEC

La fuente primaria es la interfaz SEC certificada y su contrato JSON; DuckDB es
opcional. El adaptador no modifica el repositorio fuente ni usa tablas de
auditoría como features.

Universo final:

| Energy | Utilities |
|---|---|
| CVX, DVN, OXY, CTRA, OKE, HAL | CNP, D, PEG, AEE, EIX, AEP |

Magnitudes:

```text
assets, equity, cash, long_term_debt, current_assets,
current_liabilities, revenue, net_income, operating_cash_flow, capex
```

La clave lógica es:

```text
(ticker, cik, feature_id, period_end, available_at_ts, accession_number)
```

Se conservan versiones, amendments, restatements, accession, formulario,
conceptos XBRL, fiabilidad, precisión temporal y lineage. Un flujo trimestral
normalizado puede depender de dos accessions, registradas de forma ordenada.
No se deduplica por `period_end`.

Quality gates: 12 empresas 6/6, diez magnitudes, CIK texto, timestamps UTC,
cero duplicados lógicos, cero imputación/interpolación y fuentes sin cambios.
La ejecución histórica preservó 36 amendments, un restatement y declaró 598
repeticiones idénticas colapsadas por la clave completa.

Limitaciones relevantes:

- universo fijo y sesgo de supervivencia;
- long-term debt y otras combinaciones pueden faltar por split;
- CTRA/capex tiene cinco eventos y termina en 2016-12-31;
- D/capex tiene 41 eventos y termina en 2020-03-31;
- missing posterior se expresa con masks/staleness, nunca con relleno;
- un valor sintético futuro no equivale a un estado observado verdadero.

Regeneración:

```bash
python -m synthfinance.cli build-fundamentals-pilot
```

## Mercado y targets

Tiingo EOD aporta precios y acciones corporativas. Se conservan OHLCV raw y
adjusted, `divCash`, `splitFactor`, símbolo fuente, CIK, timestamps, hashes y
lineage. `adjClose` es total-return price; los dividendos no se suman otra vez.
Los históricos completos no se redistribuyen.

El universo incluye las 12 empresas más XLE, XLU y SPY. CTRA se descarga bajo
CTRA; COG es solo alias documental y no se concatena. AEP mantiene su identidad
NASDAQ dentro del scope operativo documentado.

El calendario certificado contiene 4.039 sesiones por símbolo, 34 cierres
tempranos y cero gaps/duplicados/precios no positivos. `decision_timestamp` es
posterior al cierre oficial. Las credenciales viajan en header y los límites de
proveedor requieren retries acotados y backoff.

Targets:

```text
r[t+j] = log(adjClose[t+j] / adjClose[t+j-1])
RV20[t] = sqrt((252 / 20) * sum(r[t+j]^2, j=1..20))
return20[t] = adjClose[t+20] / adjClose[t] - 1
```

Se usan exactamente `t+1..t+20`. Un horizonte incompleto, cruzado de split,
con sesión ausente o precio no positivo es inválido. No se compactan filas para
ocultar gaps. Cada empresa tiene 3.979 targets válidos y 60 inválidos; las 720
filas inválidas totales permanecen upstream.

Regeneración live:

```bash
python -m synthfinance.cli build-market-targets
```

## Panel original as-of

El panel original es una rejilla de decisiones de mercado:

```text
shape = 48.468 × 395
primary key = (decision_date, ticker)
```

Para macro, selecciona la última publicación con
`available_at_ts <= decision_timestamp`; cinco variables globales y cinco del
sector son aplicables. Las cinco del sector contrario llevan
`applicable_mask=0` y no son missing imputable.

Para fundamentales, selecciona el periodo más reciente disponible y desempata
versiones por disponibilidad, versión y accession. Un restatement tardío de un
periodo viejo no sustituye un periodo posterior ya conocido.

`release_flag` y `filing_flag` son pulsos. `staleness_calendar_days` mide días
completos desde disponibilidad. El máximo fundamental histórico, 3.252 días,
correspondió a capex de CTRA y quedó como warning.

Roles:

| Rol | Columnas | Uso |
|---|---:|---|
| feature | 235 | candidato model-ready |
| identifier | 6 | no entrenable |
| label | 8 | target/lineage únicamente |
| lineage | 98 | no entrenable |
| trace_only | 48 | precios y trazabilidad |

Los 720 targets inválidos se conservan con `target_is_valid=false`. El pipeline
verifica hashes de inputs antes y después, cero violaciones PIT, staleness
negativa o contaminación sectorial.

```bash
python -m synthfinance.cli build-original-panel
```

## Entrada model-ready

El panel original pasa a transforms, masks y ventanas sin cambiar sus 48.468
decisiones. La autoridad de transformación es
`configs/data/panel_transforms.yaml`; el detalle está en
[MODELING_PIPELINE](MODELING_PIPELINE.md). Identificadores, labels, lineage y
niveles de precio permanecen fuera del tensor entrenable.

## Outputs, hashes y seguridad

Los Parquet, quality reports y manifests completos viven bajo
`data/processed/` ignorado. La [política del árbol de datos](../data/README.md)
y [DATASET_REGISTRY](DATASET_REGISTRY.md) registran
shape, hash, comando, autoridad y limitaciones sin duplicar manifests. No se
versionan `.env`, claves, rutas personales, cachés, DuckDB o respuestas raw.
