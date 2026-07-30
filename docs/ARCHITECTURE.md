# Arquitectura de la base común

## Estado actual

Las Fases 1 y 2 proporcionan infraestructura transversal y seguridad temporal.
La Fase 3 está en realineación: el cliente ALFRED estricto está implementado y
validado, pero los datasets macro nativos del taller todavía no existen.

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
             ├── registry.py ──► contrato histórico de 18 candidatas
             ├── macro_ingest.py ──► soporte opcional ALFRED estricto
             ├── macro_normalize.py ──► eventos ALFRED PIT opcionales
             └── macro_pipeline.py ──► prueba técnica previa, no output vigente
```

El objetivo aprobado por `AGENTS.md` y propuesto en la ADR 0003 será producir,
después de congelar exactamente 15 variables:

```text
global_native.parquet
energy_native.parquet
utilities_native.parquet
```

Los tres datasets conservarán frecuencia nativa y permanecerán separados hasta
la construcción posterior del panel original.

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
- La futura ingesta macro conservará snapshot raw o equivalente, metadata,
  parámetros saneados y hash en rutas ignoradas. Nunca persistirá secretos.
- `release_aware_latest_vintage` será el modo obligatorio del taller si se
  acepta la ADR 0003. `strict_historical_vintages` queda como extensión
  opcional y no bloqueante.
- Toda unión PIT conserva el timestamp de disponibilidad emparejado para
  auditoría.
- La Fase 3 no genera estado diario ni integra macro con fundamentales.
- TimeGAN, TimeVAE y difusión no se implementan antes del freeze común.

## Evolución prevista

La siguiente modificación productiva solo podrá ocurrir después de aprobar la
ADR 0003 y la lista de 15 variables. Cada fase añade módulos bajo
`src/synthfinance/` sin redefinir la configuración, las seeds ni el logging.
Cualquier decisión que cambie el contrato científico requiere una ADR.
