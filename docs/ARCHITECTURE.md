# Arquitectura de la base común

## Estado actual

Las Fases 0–3 están fusionadas en `develop`. La Fase 4 está en su subfase de
auditoría y propuesta no congelada.

```text
configs/project.yaml
configs/splits/default.yaml
configs/data/macro_mvp.yaml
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
             └── fundamentals_selection.py ──► auditoría y ranking train-only
```

## Flujo SEC autorizado

```text
.env local + sec_fundamentals.yaml
        │
        ├── resolver siete rutas exactas, sin discovery
        ├── validar Parquet/JSON, shapes, contrato y quality gates
        ├── comparar hash + mtime antes/después
        ├── expandir quarterly_feature_lineage_json en memoria
        ├── calcular cobertura y ranking solo con train
        └── documentar propuesta 12 × 10, sin exportar datasets
```

Parquet y JSON son la fuente primaria. DuckDB, el legado 3.181 × 24, tablas de
auditoría y Parquet auxiliares están fuera de este flujo.

La interfaz contiene estados por evento. La auditoría no construye un panel
as-of y no confunde una versión posterior con la publicación inicial.

## Límites

- Las rutas locales solo existen en `.env`; la documentación usa placeholders.
- El adaptador no escribe en la raíz SEC.
- No hay búsquedas heurísticas ni sustituciones de artefactos.
- No se imputan, winsorizan o transforman valores.
- No se mezclan quarterly, annual, YTD o TTM.
- Validation/test son warnings y no participan en el score.
- No existe todavía `fundamentals_pilot.yaml` ni selección congelada.
- No se exportan fundamentales Energy/Utilities en esta subfase.
- No se generan datos diarios ni joins macro–fundamentales.
- La Fase 5 y los modelos avanzados siguen fuera de alcance.

## Próxima frontera

Después de aprobación humana, otra subfase congelará 12 empresas y 10
magnitudes e implementará la exportación reproducible de dos datasets nativos
separados. Ese trabajo no forma parte de la auditoría actual.
