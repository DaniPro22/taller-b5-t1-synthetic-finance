# Macro MVP — estado transitorio y soporte ALFRED

## Alcance de la Fase 3

La Fase 3 está en realineación conforme al nuevo `AGENTS.md` y la ADR 0003
propuesta. El objetivo obligatorio será seleccionar exactamente 15 variables y
producir tres datasets separados en frecuencia nativa:

- global;
- Energy;
- Utilities.

La Fase 3 no genera datos diarios, no mezcla macro con fundamentales y no
implementa modelos. La lista definitiva aún no está aprobada y
`configs/data/macro_mvp.yaml` no debe modificarse hasta esa aprobación.

## Soporte técnico `strict_historical_vintages`

La corrección FRED/ALFRED ya validada se conserva como modo opcional futuro. El
cliente:

1. valida primero el código mediante `fred/series`;
2. pagina el historial mediante `fred/series/vintagedates`;
3. recupera snapshots con `output_type=2` en lotes inferiores al límite
   oficial JSON;
4. interpreta las claves dinámicas `<SERIES_ID>_YYYYMMDD`;
5. usa `output_type=4` con real-time period explícito para identificar la
   primera publicación;
6. deriva eventos de revisión solo cuando cambia el valor;
7. no guarda la respuesta raw ni la API key;
8. usa la `vintage_date` original como fecha de disponibilidad;
9. por ser una fecha sin hora, hace el dato disponible al final de ese día en
   `America/New_York` y lo almacena en UTC;
10. conserva publicación inicial, revisiones, valor anterior y lineage;
11. contabiliza los valores ausentes de fuente (`"."`) sin imputarlos.

`output_type=2` y `output_type=3` no usan el esquema fila
`date/value/realtime_start`: cada vintage aparece como una clave dinámica. El
parser soporta ambos esquemas, pero la descarga productiva usa
`output_type=2` porque permite reconstruir snapshots y revisiones sin
ambigüedad.

Este soporte no es un requisito bloqueante del taller. El modo obligatorio
propuesto es `release_aware_latest_vintage`, que deberá declarar de forma
explícita que no reconstruye necesariamente primeras publicaciones históricas.

Documentación primaria:

- [FRED series observations API](https://fred.stlouisfed.org/docs/api/fred/series_observations.html)
- [ALFRED real-time periods](https://fred.stlouisfed.org/docs/api/fred/realtime_period.html)
- [EIA API v2](https://www.eia.gov/opendata/documentation.php)
- [Baker Hughes North America rig count](https://rigcount.bakerhughes.com/na-rig-count/)
- [BEA API](https://apps.bea.gov/api/signup/)

## Estado del registro histórico

El registro actual contiene 18 conceptos del diseño anterior. No es la lista
futura de 15 y no está autorizado cambiarlo todavía. En ese registro aparecen
como habilitadas:

- semanales: `initial_jobless_claims`,
  `commercial_crude_stocks_ex_spr`, `crude_field_production`,
  `refinery_utilization`, `gasoline_stocks`;
- mensuales: `core_cpi`, `industrial_production`,
  `capacity_utilization`, `nonfarm_payrolls`;
- trimestral: `real_gdp`.

Y aparecen como bloqueadas:

- `working_natural_gas_storage`;
- `oil_gas_rig_count`;
- `energy_ppi`;
- `retail_sales`;
- `natural_gas_production`;
- `retail_electricity_sales`;
- `average_retail_electricity_price`;
- `energy_utilities_value_added`.

Los bloqueos y posibles decisiones futuras se justifican en
`docs/DECISIONS/0002-macro-mvp-blocked-series.md`. La ADR 0003 documenta la
realineación posterior. Ninguna serie puede activarse o sustituirse
silenciosamente.

La validación live confirmó que seis códigos FRED son válidos:

- `ICSA`;
- `CPILFESL`;
- `INDPRO`;
- `TCU`;
- `PAYEMS`;
- `GDPC1`.

Y que cuatro códigos configurados como FRED no existen en ese servicio:

- `WCESTUS1`;
- `WCRFPUS2`;
- `WPULEUS3`;
- `WGTSTUS1`.

El mismo texto puede identificar series legado de EIA, pero su uso requiere
aprobar y validar la ruta EIA; no se considera una sustitución automática.

## Ejecución

Solo están autorizados los tests del soporte técnico existente:

```powershell
.\.venv\Scripts\python -m pytest
```

No se debe ejecutar live `build-macro-mvp`, descargar las 15 variables ni
modificar configuración antes de aprobar la ADR y la selección.

## Artefactos del flujo anterior

La prueba técnica anterior podía escribir:

- `macro_observations_pit.parquet`;
- `macro_daily_state_pit.parquet`;
- `macro_mvp_audit.json`;
- `macro_mvp_manifest.json`.

Los JSON contienen hashes, conteos, cobertura, revisiones, fallos y nombres
relativos de archivo. No contienen claves, contenido raw ni rutas personales.
Los artefactos derivados están ignorados por Git.

No existe ninguno de estos outputs tras la validación live. No son los
productos obligatorios de la Fase 3 realineada.

## Próxima decisión

La única siguiente acción es revisar la ADR 0003 y seleccionar exactamente las
15 variables usando `docs/MACRO_VARIABLE_CANDIDATES.md`. Solo después se podrá
definir el contrato nativo, adaptar la configuración y construir:

- `global_native.parquet`;
- `energy_native.parquet`;
- `utilities_native.parquet`;
- quality report;
- manifest;
- snapshots compartibles.
