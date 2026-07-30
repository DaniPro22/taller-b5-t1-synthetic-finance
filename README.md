# Taller B5-T1 — Synthetic Finance

Base común reproducible para comparar generación condicional de series
financieras sintéticas en la predicción point-in-time de volatilidad realizada
a 20 sesiones de un portfolio Energy–Utilities.

## Estado

El proyecto ha completado técnicamente la **Fase 4: piloto fundamental
filing-event** y está pendiente de PR, CI y merge.

- Python soportado: 3.11.
- La configuración común vive en `configs/project.yaml`.
- El registry macro congela 15 variables con distribución 5/5/5.
- El registry fundamental congela 12 empresas con distribución 6/6 y diez
  magnitudes trimestrales.
- Existen tres datasets macro y dos fundamentales en frecuencia nativa.
- Conditional TimeGAN, Conditional TimeVAE y difusión no están implementados.
- Las decisiones vinculantes se encuentran en `AGENTS.md`.

## Instalación

Windows:

```powershell
.\scripts\bootstrap.ps1
```

Equivalente manual:

```powershell
py -3.11 -m venv .venv
.\.venv\Scripts\python -m pip install --requirement requirements-lock.txt
.\.venv\Scripts\python -m pip install --no-deps --editable .
```

Linux/macOS:

```bash
./scripts/bootstrap.sh
```

## Comandos disponibles

```powershell
.\.venv\Scripts\python -m synthfinance.cli validate-config
.\.venv\Scripts\python -m synthfinance.cli doctor
.\.venv\Scripts\python -m synthfinance.cli build-calendars --dry-run
.\.venv\Scripts\python -m synthfinance.cli build-macro-mvp --dry-run
.\.venv\Scripts\python -m synthfinance.cli build-fundamentals-pilot --dry-run
.\.venv\Scripts\python -m pytest
.\.venv\Scripts\python -m ruff check src tests
.\.venv\Scripts\python -m ruff format --check src tests
```

La precedencia de configuración es:

```text
argumento CLI > entorno del proceso > .env local > YAML > default seguro
```

`doctor` es read-only. La Fase 3 se documenta en `docs/MACRO_MVP.md` y la
Fase 4 en `docs/FUNDAMENTALS_PILOT.md`.

## Flujo de integración

- `main`: versión estable.
- `develop`: integración de la base común.
- `feature/common-*`: ramas temporales de la base.
- `model/*`: se crearán únicamente desde `v0.1.0-common-base`.

## Datos

Los datos completos, cachés SEC, DuckDB, secretos, manifests de ejecución y
bundles no se versionan. El repositorio contiene configuración, adaptadores
read-only, hashes y una muestra SEC pública pequeña.

## Límite de esta rama

Esta rama añade exclusivamente el registry y exportador fundamental read-only,
los dos datasets nativos, quality, manifest, muestra y bundle local. No genera
panel diario o as-of, no integra macro, no descarga mercado, no construye
targets y no inicia la Fase 5.
