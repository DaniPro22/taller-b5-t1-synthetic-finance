# Contribución

## Flujo de ramas

1. Actualizar `develop`.
2. Crear una única rama `feature/common-*` para la fase autorizada.
3. Ejecutar lint, formato y tests.
4. Abrir una PR hacia `develop`.
5. No comenzar la fase siguiente antes de aprobar y fusionar la actual.

Las ramas `model/timegan`, `model/timevae` y `model/diffusion` solo se crean
desde el tag `v0.1.0-common-base`.

## Validación mínima

```powershell
python -m ruff check src tests
python -m ruff format --check src tests
python -m pytest
python -m synthfinance.cli validate-config
python -m synthfinance.cli doctor
```

## Seguridad

- No versionar `.env`, secretos, Parquet, DuckDB, checkpoints ni datos grandes.
- No hardcodear paths personales.
- No usar datos futuros ni modificar splits, masks o métricas sin ADR.
- Los adaptadores de datos externos deben ser read-only.
- Los cambios de código deben incluir tests proporcionales.
