# Taller B5-T1 — Synthetic Finance

Base reproducible para comparar generación condicional de series macroeconómicas y fundamentales en un downstream financiero Energy–Utilities point-in-time.

## Estado

Las Fases 0–11 forman la base común técnica y están fusionadas en `develop`. La Fase 11 se cerró mediante PR #13 (`33ad162d3c4a697a05dbb98b5e8063dbf9446ad2`) y la PR #14 alineó su estado documental. La Fase 12 no está iniciada: es experimentación individual y requiere autorización tras el freeze del handoff.

- Contrato generativo: 2.0.0.
- Slots neutrales: `generator_a`, `generator_b`, `generator_c`, `generator_d`.
- Baseline compartido: `baseline_simple`, certificado.
- Test financiero: `sealed_not_evaluated`.
- Tag previsto: `v0.1.0-common-base`, todavía pendiente.

Empieza por [docs/START_HERE.md](docs/START_HERE.md). El [mapa de fases](docs/PHASE_MAP.md), la [metodología](docs/METHODOLOGY.md) y el [handoff](docs/TEAM_HANDOFF.md) separan base común, trabajo individual e integración.

## Base certificada

- Macro: 15 variables, reparto 5 globales / 5 Energy / 5 Utilities.
- Fundamentales: 12 empresas, reparto 6/6, y diez magnitudes.
- Mercado: 12 empresas objetivo y XLE/XLU/SPY.
- Panel original: 48.468 filas × 395 columnas, sin violaciones PIT.
- Panel transformado: 48.468 filas × 145 columnas, fit train-only.
- Ventanas: 1.968 generativas XNYS, 2.040 civiles y 45.144 downstream.
- Contrato generativo: input `[B,T,28]`, output `[S,B,T,25]`.
- Downstream: ventanas `[B,60,156]`, dos tareas y utility probes fijos.

Los tres retornos de mercado son contexto causal y nunca output sintético. Targets y niveles de precios quedan fuera de las features.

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

La TCN downstream se instala exclusivamente con el extra `downstream`.

## Validación común

```powershell
python -m synthfinance.cli doctor
python -m synthfinance.cli validate-config
python -m synthfinance.cli validate-constraints
python -m synthfinance.cli validate-generator-contract
python -m synthfinance.cli validate-downstream-contract
python -m pytest
python -m ruff check .
python -m ruff format --check .
```

Los builds de datos y modelos requieren autorización y fuentes locales; no son parte del onboarding mínimo.

## Fuentes de verdad

- Normas: [AGENTS.md](AGENTS.md).
- Decisiones: [índice de ADR](docs/DECISIONS/README.md).
- Valores ejecutables: `configs/` y schemas versionados.
- Transformaciones model-ready: `configs/data/panel_transforms.yaml`.
- Estado: [COMMON_PHASE_STATUS](docs/COMMON_PHASE_STATUS.md).
- Próxima acción: [NEXT_ACTION](docs/NEXT_ACTION.md).
- Datasets: [DATASET_REGISTRY](docs/DATASET_REGISTRY.md).

Se distinguen cuatro versiones: versión del proyecto/config, versión del paquete Python, versión del contrato generativo y versión del contrato downstream. No deben tratarse como un único número.

## Datos y seguridad

Los datos completos, caché SEC, DuckDB, secretos, checkpoints y manifests de ejecución no se versionan. Git conserva código, configuración, contratos, hashes y muestras públicas pequeñas. Los históricos Tiingo se regeneran con credenciales propias y la fuente SEC se consume read-only.

La precedencia de configuración es:

```text
argumento CLI > entorno del proceso > .env local > YAML > default seguro
```

Nunca imprimir ni registrar claves API o rutas personales.

## Flujo de integración

- `main`: versión estable.
- `develop`: integración común.
- `docs/*`: gobierno y documentación.
- `model/generator-*`: trabajo individual desde el tag/commit autorizado.

No se congelan cinco ratios real/sintético por defecto. Cada slot declara su arquitectura y protocolo individual sin modificar contratos comunes ni tocar test.
