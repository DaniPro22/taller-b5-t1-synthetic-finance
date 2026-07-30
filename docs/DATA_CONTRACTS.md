# Contratos de datos comunes

## Versión

La versión vigente del contrato es `0.1.0`, definida en
`configs/project.yaml`. Los modelos de filas se encuentran en
`src/synthfinance/data/schemas.py` y los controles entre filas en
`src/synthfinance/data/validation.py`.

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
(ticker, feature_id, available_at_ts, accession_number)
```

`cik` es texto para preservar ceros iniciales. `period_end` describe el
periodo contable y nunca sustituye a `available_at_ts`.

### Eventos fundamentales auditados de Fase 4.1

La auditoría read-only expande las 14 columnas candidatas quarterly usando el
lineage por celda, pero no exporta todavía `fundamental_observations_pit`.
La clave lógica propuesta para el futuro exportador es:

```text
(ticker, cik, feature_id, period_end, available_at_ts, accession_number)
```

Esta clave amplía la mínima del modelo actual para preservar:

- varias identidades CIK asociadas históricamente a un ticker;
- varios filings del mismo periodo;
- amendments;
- restatements con distinta disponibilidad;
- versiones con accessions diferentes.

Semántica de versión propuesta:

- `is_first_publication`: primera versión temporal de feature y periodo;
- `version_number`: orden por disponibilidad y accession;
- `is_amendment_component`: flag `/A` o lineage equivalente;
- `is_restatement`: versión posterior con cambio de valor;
- `previous_value`: valor conocido en la versión inmediatamente anterior.

Los stocks usan el valor instantáneo al cierre trimestral. Los flujos usan
exclusivamente la representación trimestral discreta normalizada
`quarterly_*`; no se mezclan con YTD, annual o TTM. Los nulos permanecen
explícitos y validation/test no influyen en el ranking.

## Uso

```python
from synthfinance.data.schemas import MacroObservationPIT
from synthfinance.data.validation import validate_table

record = MacroObservationPIT.model_validate(payload)
validate_table(frame, "macro_observations_pit")
```

La ADR 0003 y las 15 variables están aprobadas. La Fase 3 produce los tres
datasets separados sin interpolación, relleno diario ni integración con
fundamentales. La Fase 4 deberá producir la interfaz fundamental sin modificar
los datos SEC fuente.
