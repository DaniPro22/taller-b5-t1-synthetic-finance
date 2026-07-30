# Arquitectura de la base común

## Estado actual

Las Fases 0–3 están fusionadas en `develop`. La Fase 4 está técnicamente
certificada en su rama y pendiente de PR, CI y merge.

```text
configs/project.yaml
configs/splits/default.yaml
configs/data/macro_mvp.yaml
configs/data/fundamentals_pilot.yaml
configs/data_sources/sec_fundamentals.yaml
        │
        ├──► settings.py ──► validate-config / doctor
        └──► data/
             ├── schemas.py ──► validation.py
             ├── calendars.py ──► calendar_day / NYSE
             ├── pit.py ──► backward as-of + leakage gate
             ├── splits.py ──► train / embargo / validation / test
             ├── registry.py ──► registry macro 5/5/5
             ├── macro_ingest.py ──► FRED latest + EIA v2
             ├── macro_normalize.py
             ├── macro_pipeline.py ──► tres datasets macro nativos
             ├── fundamentals_adapter.py ──► seis artefactos SEC read-only
             ├── fundamentals_selection.py ──► auditoría train-only
             ├── fundamentals_registry.py ──► selección 6/6 × 10
             └── fundamentals_pipeline.py ──► dos datasets filing-event
```

## Flujo SEC autorizado

```text
.env local + sec_fundamentals.yaml
        │
        ├── resolver siete rutas exactas, sin discovery
        ├── validar Parquet/JSON, shapes, contrato, hashes y quality gates
        ├── cargar únicamente 12 ticker/CIK y 10 columnas allowlisted
        ├── resolver periodo, disponibilidad y accessions desde lineage
        ├── preservar versiones, amendments y restatements
        ├── separar Energy y Utilities
        └── escribir Parquet + quality + manifest + muestra + bundle
```

Parquet y JSON son la fuente primaria. DuckDB, el legado 3.181 × 24, tablas de
auditoría y Parquet auxiliares permanecen fuera del flujo.

La interfaz SEC es un estado PIT por evento. El exportador usa el lineage
específico de cada feature para reconstruir observaciones nativas y colapsa
solo estados repetidos con clave completa y valor idéntico. Los accessions
múltiples de un flujo normalizado se conservan unidos por `|`.

## Límites

- Las rutas locales solo existen en `.env`; documentación y manifests usan
  rutas relativas o placeholders.
- El adaptador no escribe en la raíz SEC y verifica hashes antes y después.
- No hay búsqueda heurística ni sustitución de artefactos.
- No se imputa, forward-fill, interpola, winsoriza ni corrige el signo.
- No se mezclan quarterly, annual, YTD, TTM o ratios.
- El ranking es train-only; validation/test son únicamente gate de viabilidad.
- Los outputs completos y el bundle son locales e ignorados.
- Solo la muestra SEC pública de 120 filas se versiona.
- No se generan datos diarios, panel as-of ni joins macro–fundamentales.
- Mercado, targets, Fase 5 y modelos avanzados siguen fuera de alcance.

## Próxima frontera

Abrir y revisar la PR de Fase 4 contra `develop`. Solo después de CI verde y
merge puede comenzar la Fase 5 de precios de mercado y targets.
