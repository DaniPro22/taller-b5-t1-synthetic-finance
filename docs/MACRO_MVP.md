# Macro MVP — contrato congelado de Fase 3

## Alcance aprobado

La ADR 0003 está aceptada. La Fase 3 congela 15 variables entre
`2010-01-01` y `2026-01-23`:

- cinco globales;
- cinco Energy;
- cinco Utilities.

El modo obligatorio es `release_aware_latest_vintage`. Conserva la historia
oficial actual y deriva disponibilidad mediante el lag conservador aprobado en
el registry. Esta representación no es un panel PIT estricto porque los valores
latest-vintage pueden contener revisiones posteriores.

La Fase 3 mantiene la frecuencia semanal, mensual o trimestral de cada fuente.
No interpola, no genera calendario diario y no integra fundamentales.

## Registry

`configs/data/macro_mvp.yaml` contiene exactamente las 15 filas aprobadas,
incluidos:

- grupo;
- fuente y código;
- endpoint, campo y facets EIA;
- frecuencia y unidad;
- semántica económica;
- transformación futura;
- constraint de agregación;
- política y días de lag;
- precisión de disponibilidad;
- vintage policy.

El loader exige:

- 15 entradas habilitadas;
- distribución 5/5/5;
- mezcla 4 semanales, 9 mensuales y 2 trimestrales;
- ausencia de frecuencia diaria;
- endpoints y facets para toda entrada EIA.

## Fuentes

FRED usa el cliente ya validado para:

1. validar cada código mediante `fred/series`;
2. descargar el historial actual con `fred/series/observations`,
   `output_type=1`;
3. tratar `"."` como missing;
4. no usar el `realtime_start` top-level como disponibilidad histórica.

EIA usa un adapter genérico dirigido por configuración:

1. valida metadata de la hoja API v2;
2. valida frecuencia, campo y nombres de facets;
3. consulta `/data/` con filtros explícitos;
4. ordena por `period`;
5. pagina con `offset` y `length` hasta `response.total`;
6. rechaza duplicados lógicos;
7. no registra `EIA_API_KEY`.

## Disponibilidad

Cada serie utiliza:

```text
fixed_calendar_days_after_reference_end
```

La fecha inferida se asigna conservadoramente al final del día
`America/New_York` y se almacena en UTC. Las filas cuya disponibilidad supera
el cutoff `2026-01-23` no entran en los datasets certificados.

## Outputs

El comando:

```powershell
python -m synthfinance.cli build-macro-mvp
```

escribe únicamente en el directorio local ignorado:

- `macro_global_native.parquet`;
- `macro_energy_native.parquet`;
- `macro_utilities_native.parquet`;
- `macro_native_quality.json`;
- `macro_native_manifest.json`.

El quality report registra por variable filas, cobertura, frecuencia, unidad,
nulos, duplicados, huecos, disponibilidad y warnings. El manifest conserva
hashes, shapes, IDs y versiones sin rutas personales ni secretos.

## Soporte opcional `strict_historical_vintages`

El cliente FRED/ALFRED corregido permanece disponible como extensión futura.
Pagina vintage dates, interpreta claves dinámicas de `output_type=2`, utiliza
`output_type=4` para primeras publicaciones y deriva revisiones. No es un gate
del taller y no se ejecuta al construir los tres datasets nativos.

Documentación primaria:

- [FRED series observations API](https://fred.stlouisfed.org/docs/api/fred/series_observations.html)
- [ALFRED real-time periods](https://fred.stlouisfed.org/docs/api/fred/realtime_period.html)
- [EIA API v2](https://www.eia.gov/opendata/documentation.php)
