# Arquitectura de la base común

## Estado actual

Las Fases 0–5 están fusionadas en `develop`. La Fase 6 está técnicamente
certificada en `feature/common-original-panel` y pendiente de PR, CI y merge.

```text
macro native 5/5/5 ───────────┐
fundamentals native 6/6 × 10 ─┼─► panel_pipeline.py ─► panel original wide
market prices 12 + 3 ─────────┤         │
decision calendar 4.039 ──────┤         ├─► quality + manifest
targets 12 × 4.039 ───────────┘         └─► column dictionary + sample
```

## Componentes vigentes

```text
configs/project.yaml
configs/splits/default.yaml
configs/data/macro_mvp.yaml
configs/data/fundamentals_pilot.yaml
configs/data/market_universe.yaml
configs/data/panel_original.yaml
configs/data_sources/sec_fundamentals.yaml
configs/data_sources/market_prices.yaml
configs/targets/market_targets_20d.yaml
        │
        ├── settings.py ─► validate-config / doctor
        └── data/
             ├── schemas.py / validation.py
             ├── calendars.py / splits.py / pit.py
             ├── macro_ingest.py / macro_normalize.py / macro_pipeline.py
             ├── fundamentals_adapter.py / fundamentals_pipeline.py
             ├── market_ingest.py / market_targets.py / market_pipeline.py
             └── panel_registry.py / panel_pipeline.py
```

## Frontera de fuentes

- SEC se consume read-only desde las rutas exactas configuradas; no se usa
  discovery, el legado 3.181 × 24 ni DuckDB como fuente primaria.
- Macro consume solo los tres Parquet certificados de Fase 3.
- Mercado consume los productos certificados de Fase 5; no llama a Tiingo.
- Todos los hashes se verifican contra manifests antes del join y otra vez al
  terminar para demostrar que las fuentes no cambiaron.

## Construcción as-of

### Macro

`available_at_ts <= decision_timestamp`, última publicación disponible. Las
cinco globales aplican a todas las empresas; las cinco Energy solo a Energy y
las cinco Utilities solo a Utilities. `applicable_mask` distingue una variable
fuera de ámbito de un valor aplicable todavía no observado (`observed_mask`).

### Fundamentales

La selección usa `(ticker, cik, feature_id)`, filtra por disponibilidad, elige
el `period_end` más reciente y luego la versión más reciente por
`available_at_ts`, `version_number`, `accession_number`. Así, un restatement
tardío de un periodo antiguo no desplaza un periodo fiscal posterior.

### Mercado y labels

Los niveles raw/adjusted de la empresa y XLE/XLU/SPY son `trace_only`. Los
targets y su lineage son `label`, nunca features. Las 720 filas inválidas se
conservan con flag y motivo.

## Estado conocido, no frecuencia inventada

El panel es diario solo porque sigue sesiones de mercado. Macro y fundamentales
son step functions acompañadas de disponibilidad, staleness, máscaras y flags.
`release_flag` y `filing_flag` son pulsos de una sesión, no estados persistentes.

## Límites de Fase 6

- No hay imputación, forward-fill de fuentes, interpolación o winsorización.
- No hay escalado, transformación, ventanas ni benchmark enmascarado.
- No hay generación sintética, constraints, modelos o downstream.
- Los outputs completos permanecen locales e ignorados; solo se versiona una
  muestra pública pequeña.

## Próxima frontera

Tras PR y merge de Fase 6, la Fase 7 congelará splits operativos, transformaciones
train-only, ventanas, máscaras y benchmark con verdad diaria. Ninguna de esas
operaciones forma parte del panel original.
