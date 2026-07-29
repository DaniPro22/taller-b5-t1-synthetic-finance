# Arquitectura de la base común

## Estado actual

Las Fases 1 y 2 proporcionan infraestructura transversal y seguridad temporal:

```text
configs/project.yaml
configs/splits/default.yaml
        │
        ├──► settings.py ──► validate-config / doctor
        │
        └──► data/
             ├── schemas.py ──► validation.py
             ├── calendars.py ──► calendar_day / NYSE
             ├── pit.py ──► backward as-of + leakage gate
             └── splits.py ──► train / embargo / validation / test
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
- Toda unión PIT conserva el timestamp de disponibilidad emparejado para
  auditoría.
- TimeGAN, TimeVAE y difusión no se implementan antes del freeze común.

## Evolución prevista

Cada fase añade módulos bajo `src/synthfinance/` sin redefinir la configuración,
las seeds ni el logging. Cualquier decisión que cambie el contrato científico
requiere una ADR.
