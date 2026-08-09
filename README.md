# Taller B5-T1 — Synthetic Finance

Base común reproducible para comparar generación condicional de series
financieras sintéticas en la predicción point-in-time de volatilidad realizada
a 20 sesiones de empresas Energy–Utilities.

## Estado

Las Fases 0–11 están fusionadas en `develop`. La **Fase 11: downstream
financiero común** quedó cerrada mediante la PR #13, con merge commit
`33ad162d3c4a697a05dbb98b5e8063dbf9446ad2`.

La Fase 12 no se ha iniciado y requiere revisión y autorización humana
explícita. El test financiero permanece `sealed_not_evaluated`.

- Python soportado: 3.11.
- Macro: 15 variables congeladas, distribución 5/5/5.
- Fundamentales: 12 empresas, distribución 6/6, y 10 magnitudes.
- Mercado: 12 empresas objetivo y XLE/XLU/SPY.
- Panel original: 48.468 filas × 395 columnas, 0 violaciones PIT.
- Panel transformado: 48.468 filas × 145 columnas, fit exclusivamente train.
- Ventanas: 1.968 generativas y 45.144 downstream, sin cruces ni embargo.
- Benchmark: 15 series y tres máscaras deterministas con test congelado.
- Conditional TimeGAN, Conditional TimeVAE y difusión no están implementados.
- Las decisiones vinculantes se encuentran en `AGENTS.md` y las ADR aceptadas.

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
.\.venv\Scripts\python -m synthfinance.cli build-market-targets --dry-run
.\.venv\Scripts\python -m synthfinance.cli build-original-panel --dry-run
.\.venv\Scripts\python -m synthfinance.cli build-original-panel
.\.venv\Scripts\python -m synthfinance.cli build-common-windows
.\.venv\Scripts\python -m synthfinance.cli build-masked-benchmark
.\.venv\Scripts\python -m synthfinance.cli validate-constraints
.\.venv\Scripts\python -m synthfinance.cli validate-generator-contract
.\.venv\Scripts\python -m synthfinance.cli build-simple-baseline
.\.venv\Scripts\python -m pytest
.\.venv\Scripts\python -m ruff check .
.\.venv\Scripts\python -m ruff format --check .
```

La precedencia de configuración es:

```text
argumento CLI > entorno del proceso > .env local > YAML > default seguro
```

`doctor` es read-only. Las Fases 3–7 se documentan en `docs/MACRO_MVP.md`,
`docs/FUNDAMENTALS_PILOT.md`, `docs/MARKET_AND_TARGETS.md` y
`docs/PANEL_ORIGINAL.md`, `docs/PHASE7_TRANSFORMS_WINDOWS.md` y
`docs/BENCHMARK_MASKED_DAILY.md`, `docs/GENERATOR_INTERFACE.md` y
`docs/SIMPLE_BASELINE.md`.

## Datos y roles

Los datos completos, cachés SEC, DuckDB, secretos y manifests de ejecución no
se versionan. El repositorio conserva configuración, código, hashes y muestras
públicas pequeñas. Los históricos Tiingo deben regenerarse con una clave propia.

El panel separa explícitamente:

- `feature`: estado macro/fundamental y máscaras permitidas;
- `trace_only`: niveles OHLCV raw/adjusted;
- `label`: targets futuros y su lineage;
- `lineage`: disponibilidad, periodos y fuentes;
- `identifier`: claves de empresa, fecha y split.

## Flujo de integración

- `main`: versión estable.
- `develop`: integración de la base común.
- `feature/common-*`: ramas secuenciales de la base.
- `model/*`: solo desde `v0.1.0-common-base` tras el freeze.

## Límite actual de la base común

La Fase 11 cerró el downstream común manteniendo intactos el contrato 2.0.0 y
los cuatro stubs neutrales. No se han iniciado la Fase 12, las mezclas
experimentales completas ni los modelos generativos avanzados.

### Validar restricciones económicas y contables

```powershell
python -m synthfinance.cli validate-constraints
```

El comando de Fase 8 valida las 15 variables macro y diez fundamentales con
fixtures independientes de datos locales. Genera quality, manifest y resultados
de proyección únicamente en `data/processed/constraints/`, que permanece
ignorado. No entrena modelos ni genera datos sintéticos.

### Validar la interfaz generativa común

```powershell
python -m synthfinance.cli validate-generator-contract
```

El smoke de Fase 9 materializa un fixture y comprueba shapes, seeds y un
checkpoint portable. Solo guarda metadatos ignorados; no ejecuta los stubs ni
persiste muestras productivas.

### Construir el baseline simple

```powershell
python -m synthfinance.cli build-simple-baseline
python -m synthfinance.cli build-downstream-dataset
python -m synthfinance.cli select-downstream-models
python -m synthfinance.cli validate-downstream-contract
```

El comando crea el índice civil 365/28, calibra exclusivamente con eventos
oficiales de train, genera un smoke causal y bridge, aplica la capa común de
proyección y conserva outputs completos únicamente en rutas ignoradas.
