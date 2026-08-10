# Taller B5-T1 — Synthetic Finance

Base reproducible y point-in-time para estudiar si trayectorias macroeconómicas y fundamentales sintéticas aportan utilidad a tareas financieras Energy–Utilities.

## Estado

Las Fases 0–11 forman la base común técnica y están fusionadas en `develop`. La PR #16 incorporó el contrato generativo 2.0.1 y cerró la reconciliación feature-specific del carry XNYS→`civil_daily`. La Fase 12 individual no está iniciada, el test financiero permanece `sealed_not_evaluated` y el tag `v0.1.0-common-base` no está autorizado hasta completar las PR 3–6 del programa pre-release.

La base congelada contiene:

- 15 variables macro, diez fundamentales y 12 empresas (seis Energy y seis Utilities);
- tres retornos de mercado reales como contexto, nunca como output sintético;
- contrato generativo `[B,T,28]` → `[S,B,T,25]`;
- `baseline_simple`, cuatro slots neutrales `generator_a`–`generator_d` y downstream común `[B,60,156]`;
- controles y utility probes fijos, con test sellado.

Empieza en [docs/START_HERE.md](docs/START_HERE.md).

## Instalación reproducible

Con Python 3.11:

```powershell
# Windows
.\scripts\bootstrap.ps1
```

```bash
# Linux/macOS
./scripts/bootstrap.sh
```

Los scripts reproducen el setup core de CI:

```bash
python -m pip install --requirement requirements-lock.txt
python -m pip install --no-deps --editable .
```

PyTorch CPU es opcional y solo se necesita para el downstream:

```bash
python -m pip install torch==2.7.1 --index-url https://download.pytorch.org/whl/cpu
```

Los validadores de configuración y generador, lint, tests y la validación
estructural downstream funcionan offline. En un clon limpio usa:

```bash
python -m synthfinance.cli validate-downstream-contract --fixture-safe
```

Ese modo devuelve `FIXTURE_CONTRACT_CERTIFIED` y no certifica el dataset real.
El comando sin el flag conserva la validación `DATASET_CERTIFIED` y requiere los
artefactos locales registrados. Las credenciales se requieren únicamente para
regeneraciones live autorizadas.

## Documentación

- operación y límites: [AGENTS.md](AGENTS.md);
- navegación: [START_HERE](docs/START_HERE.md);
- metodología: [METHODOLOGY](docs/METHODOLOGY.md);
- arquitectura: [ARCHITECTURE](docs/ARCHITECTURE.md);
- datos: [DATA_PIPELINE](docs/DATA_PIPELINE.md) y [DATASET_REGISTRY](docs/DATASET_REGISTRY.md);
- modelado: [MODELING_PIPELINE](docs/MODELING_PIPELINE.md) y [GENERATOR_INTERFACE](docs/GENERATOR_INTERFACE.md);
- trabajo individual: [TEAM_HANDOFF](docs/TEAM_HANDOFF.md);
- decisiones: [índice de ADR](docs/DECISIONS/README.md);
- estado y siguiente acción: [COMMON_PHASE_STATUS](docs/COMMON_PHASE_STATUS.md) y [NEXT_ACTION](docs/NEXT_ACTION.md).

Los documentos de `docs/archive/` conservan investigación y validaciones históricas; no son fuente normativa.

## Seguridad y alcance

No se versionan datos completos, secretos, caché SEC, checkpoints ni outputs de ejecución. Ningún trabajo individual puede cambiar contratos, splits, transforms, masks, constraints, downstream o test. No hay cinco ratios real/sintético obligatorios: cualquier protocolo posterior requiere autorización y trazabilidad propias.
