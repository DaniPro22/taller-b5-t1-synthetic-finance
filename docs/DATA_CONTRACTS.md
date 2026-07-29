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

Modelo `MacroObservationPIT`. Clave lógica:

```text
(series_id, reference_end, vintage_at_ts, release_at_ts)
```

`available_at_ts` representa cuándo el valor podía consumirse. Ni
`reference_start` ni `reference_end` pueden usarse para joins PIT.

### `macro_daily_state_pit`

Modelo `MacroDailyStatePIT`. Clave lógica:

```text
(date, series_id)
```

`official_value` solo puede estar presente cuando
`is_official_observation=true`. `last_known_value` no se interpreta como una
observación diaria nueva.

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

Esta fase no lee ni transforma datasets SEC o macro. Los adaptadores de fases
posteriores deberán producir estas interfaces sin modificar los datos fuente.
