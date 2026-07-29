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

## Uso

```python
from synthfinance.data.schemas import MacroObservationPIT
from synthfinance.data.validation import validate_table

record = MacroObservationPIT.model_validate(payload)
validate_table(frame, "macro_observations_pit")
```

Tras aprobar la ADR 0003 y exactamente 15 variables, la Fase 3 deberá definir
el contrato nativo común y producir tres datasets separados: global, Energy y
Utilities. No habrá interpolación, relleno diario ni integración con
fundamentales en esa fase. La Fase 4 deberá producir la interfaz fundamental
sin modificar los datos SEC fuente.
