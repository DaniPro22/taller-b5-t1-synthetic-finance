# Arquitectura de la base común

## Estado actual

La Fase 1 proporciona únicamente infraestructura transversal:

```text
configs/project.yaml
        │
        ▼
settings.py ──► validate-config
        │
        ├─────► doctor
        ├─────► logging_utils.py
        └─────► reproducibility.py
```

La configuración se resuelve con precedencia:

```text
CLI > entorno del proceso > .env local > YAML > default seguro
```

## Límites

- `doctor` no escribe archivos ni abre tablas fuente.
- Los paths locales se obtienen de `.env`, nunca del código versionado.
- Los datos SEC se consumirán mediante adaptadores read-only en la Fase 4.
- Schemas, calendarios, PIT joins y splits pertenecen a la Fase 2.
- TimeGAN, TimeVAE y difusión no se implementan antes del freeze común.

## Evolución prevista

Cada fase añade módulos bajo `src/synthfinance/` sin redefinir la configuración,
las seeds ni el logging. Cualquier decisión que cambie el contrato científico
requiere una ADR.
