# Macro MVP point-in-time

## Alcance de la Fase 3

Esta fase congela el registro de las 18 variables macro de baja frecuencia,
implementa la ingesta read-only que puede demostrar disponibilidad histórica y
produce las dos tablas macro canónicas. No implementa transformaciones
train-only, anchors diarios, ventanas, máscaras, benchmark, fundamentales ni
modelos.

La definición completa vive en `configs/data/macro_mvp.yaml`. El loader exige:

- exactamente 7 series semanales, 9 mensuales y 2 trimestrales;
- `series_id` únicos;
- source code y política de release resueltos en toda serie habilitada;
- motivo explícito en toda serie bloqueada;
- campos de transformación, inversión, bounds y agregación presentes.

## Fuentes y disponibilidad

Las diez series habilitadas usan la API de FRED con semántica ALFRED:
`output_type=3`, que devuelve nuevas observaciones y revisiones junto con
`realtime_start`. El adaptador:

1. pide vintages hasta el final del horizonte configurado;
2. no guarda la respuesta raw ni la API key;
3. usa `realtime_start` como fecha de release y vintage;
4. por ser una fecha sin hora, hace el dato disponible al final de ese día en
   `America/New_York` y lo almacena en UTC;
5. conserva todas las revisiones y su número;
6. contabiliza los valores ausentes de fuente (`"."`) sin imputarlos.

Documentación primaria:

- [FRED series observations API](https://fred.stlouisfed.org/docs/api/fred/series_observations.html)
- [ALFRED real-time periods](https://fred.stlouisfed.org/docs/api/fred/realtime_period.html)
- [EIA API v2](https://www.eia.gov/opendata/documentation.php)
- [Baker Hughes North America rig count](https://rigcount.bakerhughes.com/na-rig-count/)
- [BEA API](https://apps.bea.gov/api/signup/)

## Estado congelado del registro

Series habilitadas:

- semanales: `initial_jobless_claims`,
  `commercial_crude_stocks_ex_spr`, `crude_field_production`,
  `refinery_utilization`, `gasoline_stocks`;
- mensuales: `core_cpi`, `industrial_production`,
  `capacity_utilization`, `nonfarm_payrolls`;
- trimestral: `real_gdp`.

Series bloqueadas:

- `working_natural_gas_storage`;
- `oil_gas_rig_count`;
- `energy_ppi`;
- `retail_sales`;
- `natural_gas_production`;
- `retail_electricity_sales`;
- `average_retail_electricity_price`;
- `energy_utilities_value_added`.

Los bloqueos y posibles decisiones futuras se justifican en
`docs/DECISIONS/0002-macro-mvp-blocked-series.md`. Una serie bloqueada no puede
activarse mediante un fixture ni sustituirse silenciosamente.

## Ejecución

Validación totalmente read-only:

```powershell
.\.venv\Scripts\python -m synthfinance.cli build-macro-mvp --dry-run
```

Construcción live, si `FRED_API_KEY` está configurada en `.env`:

```powershell
.\.venv\Scripts\python -m synthfinance.cli build-macro-mvp
```

Ejecución offline para tests o auditoría:

```powershell
.\.venv\Scripts\python -m synthfinance.cli build-macro-mvp `
  --fixture ruta/al/fixture.json `
  --allow-partial
```

`--allow-partial` solo acepta fallos o ausencias entre las diez series
habilitadas y siempre los registra. No convierte en válidas las ocho series
bloqueadas.

## Artefactos

Por defecto se escriben en `PROJECT_DATA_ROOT/processed/macro`, o en
`data/processed/macro` si la raíz no está configurada:

- `macro_observations_pit.parquet`;
- `macro_daily_state_pit.parquet`;
- `macro_mvp_audit.json`;
- `macro_mvp_manifest.json`.

Los JSON contienen hashes, conteos, cobertura, revisiones, fallos y nombres
relativos de archivo. No contienen claves, contenido raw ni rutas personales.
Los artefactos derivados están ignorados por Git.

El estado diario usa calendario civil. En cada fecha conserva exclusivamente
el último valor legalmente disponible. Si un mismo release revisa varios
periodos, el estado usa el periodo de referencia más reciente; la tabla de
observaciones conserva todos los periodos y revisiones para auditoría.
