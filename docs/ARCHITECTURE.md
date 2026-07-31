# Arquitectura de la base común

## Estado actual

Las Fases 0–4 están fusionadas en `develop`; la Fase 4 se cerró mediante la
PR #6. La Fase 5 está activa únicamente en su subfase de auditoría de proveedor,
cobertura, identidades y contrato de targets.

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
- Los históricos completos, outputs productivos de mercado, Fase 6 y modelos
  avanzados siguen fuera de alcance.

## Frontera de mercado y targets

La Fase 4 está fusionada mediante PR #6. La primera subfase de Fase 5 añade
solo un núcleo matemático puro y una propuesta de contrato:

```text
Tiingo EOD (futuro adapter, todavía no implementado)
        │
        ├── metadata + muestra live no persistida
        ├── registry propuesto de 12 empresas + XLE/XLU/SPY
        └── futuro market_prices_native.parquet
                    │
calendars.py ──► sesiones/cierres XNYS
splits.py ─────► train / validation / test
                    │
market_targets.py ──► RV20 + future_total_return_20d
                         (funciones puras; fixtures únicamente)
```

`market_targets.py` alinea cada activo a la rejilla oficial de sesiones. Una
fila ausente permanece ausente e invalida el target; no se compacta el
horizonte ni se interpola. `max_target_market_timestamp` hace explícito el
último dato futuro usado solo como label.

La ADR 0004 sigue `Proposed`. No existen adapter productivo, configuración
congelada, históricos completos, outputs de mercado, panel diario ni Fase 6.

## Próxima frontera

Revisar y aprobar o corregir ADR, símbolos, aliases y fórmulas. Solo después
podrá implementarse la descarga histórica completa y el pipeline productivo
de targets.
