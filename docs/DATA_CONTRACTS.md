# Contratos de datos comunes

## Versiones y autoridades

El repositorio mantiene versiones separadas:

- proyecto/config común: `0.1.0` en `configs/project.yaml`;
- paquete Python: `0.1.0.dev1` en `pyproject.toml`;
- contrato generativo: `2.0.1` en `configs/models/common_contract.yaml`;
- contrato downstream: `1.0.0` en `configs/downstream/common.yaml`.

No son alias ni se actualizan automáticamente entre sí. Los modelos de filas
se encuentran en `src/synthfinance/data/schemas.py` y los controles entre
filas en `src/synthfinance/data/validation.py`.

### Remediación pre-release del carry civil

El contrato 2.0.0 y ADR 0007 describían el retorno arrastrado en una fecha no
bursátil con `observed_mask=0`; ADR 0008, el baseline y la materialización
posterior lo trataban como contexto conocido después de la primera observación
y reservaban un flag separado para indicar que no llegó un retorno nuevo.

La remediación 2.0.1 clasifica la diferencia como cambio productivo observable
y fija una semántica feature-specific. Para cada retorno, solo una fila con
valor finito y su `observed_mask=1` puede avanzar la última observación válida.
`conditioning_observed_mask=1` significa que existe contexto válido conocido;
`market_new_observation_flag=1` significa que esa feature recibió una
observación válida en esa fecha civil. Antes de la primera observación válida,
ambos permanecen a cero y el valor neutral no se convierte en observación.

Los feature schemas y sus hashes no cambian. Los checkpoints 2.0.0 son
incompatibles con runtime 2.0.1 y se rechazan sin migración ni reetiquetado. La
deuda queda cerrada en el head de esta remediación, pero
`v0.1.0-common-base` sigue bloqueado hasta su verificación post-merge. Ningún
slot individual puede reinterpretar esta semántica.

Trazabilidad de la remediación:

| Identidad | Antes (develop `aa52d05`) | Después (head 2.0.1) |
|---|---|---|
| Contract version | `2.0.0` | `2.0.1` |
| SHA-256 `common_contract.yaml` | `25c5ef90de108d3917529ef658020b11d1f6f6b01d323ac76a4ea99142feb621` | `da38b9bdfc91c196511e99a40e37b0b88892292fa2414c0e77be12cffeee563b` |
| SHA-256 `baseline.yaml` | `e3c9b7b6f39ff31c15fcbde1fcedfe6e3701390e0fff43e2e8c426c839e0cb63` | `38030336e1b7cafc9be5e410b3530d7fb0472fe10bc88c7cc56ffdff097155a9` |
| Baseline code fingerprint | `42c402f21ae11dd4aaeecabc762b0f1b22c21524f124a0d7781485af31d8e1d4` | `a453783447b01fb744e776b6c90e06c9769c212e5ac2415e6d7a71ba878e2ce5` |
| Input feature schema hash | `393c3eac8b7955887b2429d6e486c9d13251273df5ddb84a33bd1d67aecdd59f` | sin cambio |
| Generated feature schema hash | `8750c1bae3cb9a33d2fddbb5cd5db1f1198bee6fdf033183417764483f1478d6` | sin cambio |

Los hashes de configs y código cambian porque la versión, metadata de carry,
compatibilidad de checkpoint y materialización productiva cambian. Los hashes
de feature schema no cambian porque nombres, orden y cardinalidades permanecen
idénticos.

## Principios

- Los timestamps de release, disponibilidad y decisión son timezone-aware.
- El almacenamiento temporal canónico utiliza UTC.
- Los modelos rechazan campos desconocidos, infinitos y valores incompatibles.
- La validación tabular comprueba columnas obligatorias, claves lógicas,
  orden cronológico y dtypes UTC.
- La validación tabular permite columnas fuente adicionales para conservar
  lineage, pero valida estrictamente todas las columnas canónicas.
- Los nulos autorizados permanecen explícitos; no se imputan en esta capa.

## Tablas

### Datasets macro nativos de Fase 3

Los outputs obligatorios son:

```text
macro_global_native.parquet
macro_energy_native.parquet
macro_utilities_native.parquet
```

Cada uno contiene exactamente cinco `series_id` de un único grupo y conserva
el contrato largo de `MacroObservationPIT`, más
`is_interpolated=false`. Solo admite frecuencias `weekly`, `monthly` y
`quarterly`.

En `release_aware_latest_vintage`:

- `vintage_at_ts` es nulo;
- `is_revision=false`;
- `availability_precision=inferred`;
- `available_at_ts` se deriva del final del periodo más el lag congelado;
- `request_lineage_json` conserva endpoint, campo, facets, fuente, hash,
  política y lag sin secretos;
- no se crean observaciones entre periodos oficiales.

`macro_native_quality.json` y `macro_native_manifest.json` completan el
contrato con QA, shapes, hashes y lineage de configuración.

### `macro_observations_pit`

Esta interfaz corresponde al soporte opcional
`strict_historical_vintages` ya validado técnicamente. Se conserva para el TFM
y para análisis futuros, pero no constituye el output obligatorio de la Fase 3
realineada.

Modelo `MacroObservationPIT`. Clave lógica:

```text
(series_id, reference_end, vintage_at_ts, release_at_ts)
```

`available_at_ts` representa cuándo el valor podía consumirse. Ni
`reference_start` ni `reference_end` pueden usarse para joins PIT.
La Fase 3 obtiene `vintage_date` mediante
`fred/series/vintagedates` y snapshots `output_type=2`. Al tener precisión de
fecha, se normaliza al final del día en Nueva York y después a UTC. Las
revisiones no se deduplican.

La tabla conserva además estas columnas de lineage:

```text
observation_date
vintage_date
is_initial_release
previous_value
request_lineage_json
```

`is_revision` solo se activa cuando el valor cambia respecto al vintage
anterior. `previous_value` permanece nulo cuando ALFRED no permite reconstruir
el valor previo.

### `macro_daily_state_pit`

Esta tabla está implementada y probada para el flujo ALFRED anterior. La Fase 3
realineada no la generará. El estado diario se construirá en una fase posterior
del panel original o por los métodos generativos, según corresponda.

Modelo `MacroDailyStatePIT`. Clave lógica:

```text
(date, series_id)
```

`official_value` solo puede estar presente cuando
`is_official_observation=true`. `last_known_value` no se interpreta como una
observación diaria nueva.
El estado se construye en calendario civil y conserva el último valor
disponible mediante join PIT hacia atrás. El split refleja la fecha nominal;
el embargo se aplicará posteriormente a muestras y ventanas de sesiones.

### `synthetic_daily_samples`

Modelo `SyntheticDailySample`. Clave lógica:

```text
(run_id, sample_id, series_id, date)
```

Exige `is_synthetic=true`, lineage JSON válido, cuantiles ordenados cuando
están completos y timestamps de disponibilidad en UTC.

### `fundamental_observations_pit`

Modelo `FundamentalObservationPIT`. Clave lógica:

```text
(ticker, cik, feature_id, period_end, available_at_ts, accession_number)
```

`cik` es texto para preservar ceros iniciales. `period_end` describe el
periodo contable y nunca sustituye a `available_at_ts`.

### Fundamentales nativos de Fase 4

Los outputs certificados son:

```text
fundamentals_energy_native.parquet
fundamentals_utilities_native.parquet
fundamentals_native_quality.json
fundamentals_native_manifest.json
```

Los dos Parquet están en formato largo y frecuencia
`quarterly_filing_event`. La clave lógica es:

```text
(ticker, cik, feature_id, period_end, available_at_ts, accession_number)
```

Esta clave preserva:

- varias identidades CIK asociadas históricamente a un ticker;
- varios filings del mismo periodo;
- amendments;
- restatements con distinta disponibilidad;
- versiones con accessions diferentes.

Semántica de versión:

- `is_initial_publication`: primera versión temporal de feature y periodo;
- `version_number`: orden por disponibilidad y accession;
- `is_amendment`: form `/A` o lineage equivalente;
- `is_restatement`: versión posterior con cambio de valor;
- `previous_value`: valor conocido en la versión inmediatamente anterior.

Los stocks usan el valor instantáneo al cierre trimestral. Los flujos usan
exclusivamente la representación trimestral discreta normalizada
`quarterly_*`; no se mezclan con YTD, annual, TTM o ratios. Para flujos,
`period_start` es el inicio del trimestre normalizado; para stocks es nulo.

Los flujos normalizados que dependen de dos filings conservan ambos accessions
unidos por `|`. Solo se colapsan estados repetidos con clave completa y valor
idéntico, declarados en quality. Nunca se deduplica por `period_end`.

Los ausentes no se convierten en observaciones falsas: permanecen como
coverage/gaps y futura máscara. No hay imputación, forward-fill, interpolación,
winsorización o valor absoluto de capex. Validation/test son solo gate de
viabilidad empresarial y no influyen en el ranking train-only.

## Uso

```python
from synthfinance.data.schemas import MacroObservationPIT
from synthfinance.data.validation import validate_table

record = MacroObservationPIT.model_validate(payload)
validate_table(frame, "macro_observations_pit")
```

Las Fases 3 y 4 producen cinco datasets nativos separados sin interpolación,
relleno diario ni integración macro–fundamentales. La fuente SEC permanece
externa, certificada e intacta.

### Contrato congelado de mercado EOD

La ADR 0004 está `Accepted`. La tabla nativa conserva por símbolo y sesión:

```text
symbol, canonical_ticker, cik, sector, role,
session_date, market_open_ts, market_close_ts, decision_timestamp,
open, high, low, close, volume,
adj_open, adj_high, adj_low, adj_close, adj_volume,
div_cash, split_factor, currency,
source, source_symbol, download_timestamp,
request_lineage_json, raw_record_hash, quality_flag
```

El `date` de Tiingo es una etiqueta date-only de sesión. La hora de decisión
es el cierre oficial del calendario XNYS, no medianoche UTC ni el timestamp de
descarga. Raw y adjusted se conservan juntos; no hay forward-fill ni
interpolación. `adj_close` se propone como precio total return para labels y su
nivel no podrá incorporarse después como feature sin transformación.

### Contrato congelado de targets de 20 sesiones

```text
ticker, session_date, decision_timestamp, split,
horizon_sessions, horizon_start, horizon_end,
rv20, future_total_return_20d,
target_is_valid, target_invalid_reason,
max_target_market_timestamp
```

Fórmulas:

```text
r[t+j] = log(P[t+j] / P[t+j-1]), j=1..20
rv20 = sqrt((252 / 20) * sum(r[t+j]^2, j=1..20))
future_total_return_20d = P[t+20] / P[t] - 1
```

Solo las doce empresas reciben labels. XLE, XLU y SPY permanecen como
benchmarks. Un label es inválido si no existen exactamente las próximas 20
sesiones, falta cualquier precio de `t..t+20`, un precio no es positivo o el
horizonte cruza un split. Las últimas 20 sesiones quedan inválidas. No se usan
precios posteriores a `decision_timestamp` como features; los timestamps
futuros se conservan únicamente como lineage del label.

### Panel original wide de Fase 6

Output canónico:

```text
data/processed/panel/original/panel_original_asof.parquet
primary key = (decision_date, ticker)
shape = 48.468 × 395
```

Cada familia macro usa el prefijo `macro_{series_id}__` y conserva como mínimo:

```text
value, applicable_mask, observed_mask, available_at_ts,
staleness_calendar_days, release_flag, reference_end,
native_frequency, availability_precision, source
```

Cada familia fundamental usa `fundamental_{feature_id}__` y conserva:

```text
value, applicable_mask, observed_mask, available_at_ts,
staleness_calendar_days, filing_flag, period_end, version_number,
accession_number, form, is_initial_publication, is_amendment,
is_restatement, is_reliable, availability_precision, unit, feature_type, source
```

`applicable_mask=0` significa que la macro sectorial no corresponde a la
empresa; no es un missing imputable. `observed_mask=0` significa que no existe
valor conocido as-of para una variable aplicable. Staleness se mide en días
civiles completos desde disponibilidad hasta decisión.

La selección fundamental elige primero el `period_end` más reciente disponible
y después la última versión dentro del periodo. Los flags de publicación son
pulsos de una decisión. Los niveles de precio son `trace_only`; targets y su
lineage son `label`; ninguno es entrenable en esta fase.

## Contratos model-ready de Fase 7

### Panel transformado

`configs/data/panel_transforms.yaml` es la autoridad ejecutable para la
selección, transformación, escalado y orden model-ready. Los campos de
transformación de registries nativos conservan semántica de origen, pero no
reemplazan este contrato.

```text
data/processed/transforms/panel_transformed.parquet
shape = 48.468 × 145
```

Cada valor transformado termina en `__scaled`. Macro se escala por feature;
fundamentales por `(ticker, feature)`; retornos de mercado por feature. El
estado reversible se persiste en `panel_transform_state.json` con mediana, Q1,
Q3, IQR, escala y fallback. Los inputs autorizados se enumeran explícitamente
en `model_input_columns`; targets y niveles de precio no pueden aparecer.

Un valor neutral cero solo es interpretable junto a su máscara:

```text
observed_mask = 0     valor aplicable aún no observado
applicable_mask = 0   variable sectorial fuera del dominio de la empresa
```

### Índices de ventanas

`generative_window_index.parquet` usa clave `window_id`, lookback 252 y stride
20. `downstream_window_index.parquet` usa lookback 60 y stride 1. Ambos guardan
ticker, split, fechas, filas de origen, hashes y configuración; no materializan
tensores. El segundo referencia externamente los dos labels y exige
`target_is_valid=true` en la fecha final.

### Benchmark enmascarado

```text
benchmark_truth_daily.parquet       # verdad de evaluación, acceso restringido
masked_daily_benchmark.parquet      # input neutral y observed_mask
benchmark_masks.parquet             # máscara determinista auditable
benchmark_test_manifest.json        # test congelado
```

El input enmascarado no contiene columnas de verdad o retorno. La unión futura
con verdad se hará únicamente durante evaluación mediante `(ticker, date,
mask_scheme)`. El primer retorno de cada split es ausente para impedir calcular
diferencias a través de fronteras.
## Contrato de restricciones de Fase 8

Los 25 `ConstraintSpec` se resuelven desde:

- `configs/constraints/macro.yaml`;
- `configs/constraints/fundamentals.yaml`;
- `configs/constraints/projection.yaml`.

Cada spec fija `variable_id`, dominio, tipo, unidad, transformación inversa,
bounds, `abs_tol`, `rel_tol`, resolución, justificación y calendario. El loader
compara IDs, tipos y unidades con los registries de datos congelados.

Una proyección devuelve como mínimo:

```text
raw_value, projected_value, raw_residual, projected_residual,
projection_cost, constraint_ids, tolerance, converged, warnings,
lineage, mode, projected_model_value (opcional)
```

`raw_value` y `projected_value` están siempre en unidades originales y
`float64`. `projected_model_value` solo existe cuando la entrada era
model-ready. Missing y no aplicabilidad se conservan mediante máscaras y no se
tratan como observaciones. Toda incompatibilidad es un error explícito.

La clave semántica del modo causal es:

```text
anchor.available_at_ts <= as_of_timestamp
```

`bridge_reconstruction` puede violar deliberadamente esa dirección temporal
solo para reconstrucción retrospectiva y queda bloqueado para downstream.

## Contratos generativos de Fase 9

El orden de ejes es `WindowBatch=[B,T,28]` y
`RawGeneratedBatch/GeneratedBatch=[S,B,T,25]`. Valores model-ready usan
`float32`; originales/proyectados `float64`; máscaras y event flags `int8`;
seeds `uint64`; timestamps `datetime64[ns]`.

`WindowBatch` conserva values, observed/applicable masks, staleness, event
flags, timestamps, identidades, split, calendario, modo, features, hashes y
lineage. No admite labels, targets ni niveles de precio. Los tres retornos de
mercado permanecen conditioning-only y las 25 macro/fundamentales forman el
output generado. `RawGeneratedBatch` solo contiene muestras raw.
`GeneratedBatch` conserva raw y projected en
espacios model-ready y original. El detalle está en
`docs/GENERATOR_INTERFACE.md` y `configs/models/common_contract.yaml`.

## Contratos del baseline simple de Fase 10

`civil_generative_window_index.parquet` contiene ventanas de 365 días civiles,
stride 28, sin padding, dentro de un único split y respetando el embargo. No
reemplaza el índice XNYS de 252 sesiones.

La materialización añade, sin cambiar los ejes ni features de `WindowBatch` 2.0.1:

- `conditioning_observed_mask`: información válida conocida disponible para condicionar;
- `applicable_mask`: aplicabilidad por sector o empresa;
- `anchor_mask`: anchors puntuales de stock/reference;
- `aggregate_constraint_context`: periodo, aggregate, disponibilidad y lineage;
- `generation_mask`: posiciones que debe producir el generador;
- `market_new_observation_flag`: distingue una observación válida nueva del carry as-of.

La salida diaria de `flow_sum` es una contribución al total; la de
`flow_average` es un nivel diario. `stock_endpoint` y `reference_value` son
niveles latentes con anchors puntuales. El agregado repetido del panel as-of no
se convierte en observaciones diarias.

## Contrato downstream de Fase 11

`downstream_feature_schema.json` congela un tensor `[B,60,156]` con orden hasheado. Incluye 28
valores model-ready, máscaras/staleness/event flags autorizados y 25 canales `generated_mask`.
Labels, `target_is_valid`, precios en nivel, timestamps técnicos, lineage y metadata de generación
quedan fuera del tensor.

Los dos labels permanecen externos. RV20 usa log con suelo `1e-8` y estandarización train-only; el
retorno conserva signo y se estandariza train-only. Ambos transforms son invertibles.

Todo acceso exige `allowed_splits`; el default es train/validation y test está deshabilitado. La
metadata de schema y cardinalidad puede leerse sin valores mediante footer Parquet.
