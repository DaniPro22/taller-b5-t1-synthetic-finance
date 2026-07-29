# Taller B5-T1 — Synthetic Finance

Base común reproducible para comparar generación condicional de series
financieras sintéticas en la predicción point-in-time de volatilidad realizada
a 20 sesiones de un portfolio Energy–Utilities.

## Estado

El proyecto está en **Fase 1: scaffold y entorno**.

- Python soportado: 3.11.
- La configuración común vive en `configs/project.yaml`.
- La CLI contiene únicamente `doctor` y `validate-config`.
- Conditional TimeGAN, Conditional TimeVAE y difusión no están implementados.
- Las decisiones vinculantes se encuentran en `AGENTS.md`.

## Instalación en Windows

```powershell
.\scripts\bootstrap.ps1
```

Equivalente manual:

```powershell
py -3.11 -m venv .venv
.\.venv\Scripts\python -m pip install --requirement requirements-lock.txt
.\.venv\Scripts\python -m pip install --no-deps --editable .
```

En Linux/macOS:

```bash
./scripts/bootstrap.sh
```

## Comandos de Fase 1

```powershell
.\.venv\Scripts\python -m synthfinance.cli validate-config
.\.venv\Scripts\python -m synthfinance.cli doctor
.\.venv\Scripts\python -m pytest
.\.venv\Scripts\python -m ruff check src tests
.\.venv\Scripts\python -m ruff format --check src tests
```

La precedencia de configuración es:

```text
argumento CLI > entorno del proceso > .env local > YAML > default seguro
```

`doctor` es read-only: comprueba versión de Python, dependencias, rutas,
permisos, disponibilidad configurada de datos y GPU sin crear archivos.

## Flujo de integración

- `main`: versión estable.
- `develop`: integración de la base común.
- `feature/common-*`: ramas temporales de construcción de la base.
- `model/*`: se crearán únicamente desde el tag `v0.1.0-common-base`.

## Datos

Los datos completos, cachés SEC, bases DuckDB, secretos y checkpoints no se
versionan. El repositorio contiene configuración y adaptadores read-only; las
rutas locales pertenecen a `.env`, que está ignorado por Git.

## Límite de esta rama

Esta rama no contiene schemas PIT, calendarios, joins, generadores, constraints
ni downstream. Esos componentes pertenecen a las fases posteriores.
