# Arquitectura de la base común

## Estado actual

Las Fases 1 a 3 proporcionan infraestructura transversal, seguridad temporal
y la primera fuente canónica:

```text
configs/project.yaml
configs/splits/default.yaml
configs/data/macro_mvp.yaml
        │
        ├──► settings.py ──► validate-config / doctor
        └──► data/
             ├── schemas.py ──► validation.py
             ├── calendars.py ──► calendar_day / NYSE
             ├── pit.py ──► backward as-of + leakage gate
             ├── splits.py ──► train / embargo / validation / test
             ├── registry.py ──► 18 series congeladas
             ├── macro_ingest.py ──► validación FRED + vintages ALFRED read-only
             ├── macro_normalize.py ──► observaciones/estado diario PIT
             └── macro_pipeline.py ──► Parquet + audit + manifest
```

La configuración se resuelve con precedencia:

```text
CLI > entorno del proceso > .env local > YAML > default seguro
```

## Límites

- `doctor` no escribe archivos ni abre tablas fuente.
- Los paths locales se obtienen de `.env`, nunca del código versionado.
- Los datos SEC se consumirán mediante adaptadores read-only en la Fase 4.
- Los calendarios no dependen de datos fuente y `build-calendars --dry-run` no
  escribe archivos.
- `build-macro-mvp --dry-run` valida el registro y presencia de credenciales
  sin red ni escrituras.
- La ingesta no persiste respuestas raw ni secretos. Las fuentes sin
  disponibilidad histórica demostrable quedan bloqueadas.
- Toda unión PIT conserva el timestamp de disponibilidad emparejado para
  auditoría.
- TimeGAN, TimeVAE y difusión no se implementan antes del freeze común.

## Evolución prevista

Cada fase añade módulos bajo `src/synthfinance/` sin redefinir la configuración,
las seeds ni el logging. Cualquier decisión que cambie el contrato científico
requiere una ADR.
