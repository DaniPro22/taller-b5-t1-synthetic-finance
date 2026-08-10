# Empieza aquí

## Qué es este repositorio

`synthfinance` es la base reproducible y point-in-time del Taller B5-T1 para comparar métodos de generación de series macroeconómicas y fundamentales en un problema financiero Energy–Utilities. Incluye datos y contratos comunes, un baseline generativo simple y un downstream financiero congelado; no incluye las implementaciones individuales de los cuatro slots avanzados.

## Estado actual

- Fases 0–11: base común técnicamente completada y fusionada en `develop`.
- PR #13: cierre técnico de la Fase 11.
- PR #14: remediación documental post-merge.
- Fase 12: no iniciada; corresponde a trabajo individual.
- Test financiero: `sealed_not_evaluated`.
- Contrato generativo vigente: 2.0.1.
- PR #15: gobierno y handoff fusionados en `develop` mediante `aa52d05fc4f692c19ad0c5cf3835d5d7c27e8658`.
- Freeze/tag `v0.1.0-common-base`: bloqueado hasta fusionar y verificar post-merge la remediación contractual 2.0.1 del carry XNYS→`civil_daily`.

El detalle operativo está en [COMMON_PHASE_STATUS](COMMON_PHASE_STATUS.md); la única acción autorizada está en [NEXT_ACTION](NEXT_ACTION.md).

## Ruta de lectura inicial

1. [AGENTS](../AGENTS.md): normas operativas y límites.
2. [TEAM_HANDOFF](TEAM_HANDOFF.md): trabajo de cada integrante.
3. [GENERATOR_INTERFACE](GENERATOR_INTERFACE.md): contrato vigente 2.0.1.
4. [ADR 0010](DECISIONS/0010-common-base-boundary.md): frontera común/individual.

La lectura técnica ampliada se organiza más abajo; no es obligatoria completa
durante el primer día.

## Instalación reproducible y comprobación mínima

Python soportado: 3.11.

El setup obligatorio usa los scripts bootstrap:

```powershell
# Windows
.\scripts\bootstrap.ps1
```

```bash
# Linux/macOS
./scripts/bootstrap.sh
```

Ambos crean `.venv` con Python 3.11 y ejecutan los mismos pasos de instalación
que CI:

```text
python -m pip install --requirement requirements-lock.txt
python -m pip install --no-deps --editable .
```

Después de activar `.venv` —o usando la ruta explícita de su intérprete—, la
validación offline del primer día es:

```bash
python -m synthfinance.cli validate-config --json-output
python -m synthfinance.cli doctor --json-output
python -m ruff check src tests
python -m ruff format --check src tests
python -m pytest
```

No usar `pip install -e ".[dev]"` como procedimiento normativo.

El downstream CPU es opcional y se instala después del core exactamente como
en CI:

```bash
python -m pip install torch==2.7.1 --index-url https://download.pytorch.org/whl/cpu
```

`validate-generator-contract` funciona con el core;
`validate-downstream-contract` se ejecuta tras instalar el extra CPU. Estos
controles son offline y no autorizan entrenamientos, generación o evaluación
de test. Las credenciales solo se requieren para regeneraciones live.

## Fuentes de verdad

| Tema | Autoridad |
|---|---|
| Normas operativas | [AGENTS.md](../AGENTS.md) |
| Decisiones | ADR Accepted en [DECISIONS](DECISIONS/README.md) |
| Valores ejecutables | `configs/` y schemas versionados |
| Transformaciones model-ready | `configs/data/panel_transforms.yaml` |
| Contrato generativo | `configs/models/common_contract.yaml` |
| Estado | [COMMON_PHASE_STATUS](COMMON_PHASE_STATUS.md) |
| Próxima acción | [NEXT_ACTION](NEXT_ACTION.md) |
| Datasets | [DATASET_REGISTRY](DATASET_REGISTRY.md) |
| Handoff individual | [TEAM_HANDOFF](TEAM_HANDOFF.md) |

Ante una contradicción, no improvisar: detenerse, abrir un issue y resolverla mediante la autoridad correspondiente.

## Documentación activa e histórica

Son documentos activos los enlazados en la ruta de lectura y las ADR Accepted. Los documentos de auditoría, propuestas y cierres de fases conservan evidencia histórica; no sustituyen configuración, contrato ni estado actual. Una ADR Proposed tampoco debe tratarse como decisión aprobada.

Un nuevo integrante debe leer como mínimo `AGENTS.md`, esta página, `TEAM_HANDOFF.md`, el contrato generativo y las ADR 0007, 0009 y 0010 antes de crear su rama.

## Specialized references

Estas referencias se consultan según la tarea; no forman parte de la lectura
obligatoria completa del primer día.

| Finalidad | Referencia |
|---|---|
| Contribution workflow | [CONTRIBUTING](CONTRIBUTING.md) |
| Market/targets | [MARKET_AND_TARGETS](MARKET_AND_TARGETS.md) |
| PIT panel | [PANEL_ORIGINAL](PANEL_ORIGINAL.md) |
| Transformations/windows | [PHASE7_TRANSFORMS_WINDOWS](PHASE7_TRANSFORMS_WINDOWS.md) |
| Masked-daily benchmark | [BENCHMARK_MASKED_DAILY](BENCHMARK_MASKED_DAILY.md) |
| Baseline generator | [SIMPLE_BASELINE](SIMPLE_BASELINE.md) |

Rutas recomendadas:

- nuevo integrante: `AGENTS` → `TEAM_HANDOFF` → `GENERATOR_INTERFACE` → ADR 0010;
- revisor técnico: [METHODOLOGY](METHODOLOGY.md) → [ARCHITECTURE](ARCHITECTURE.md) → [DATA_CONTRACTS](DATA_CONTRACTS.md) → [DATASET_REGISTRY](DATASET_REGISTRY.md);
- consulta histórica o especializada: [índice de ADR](DECISIONS/README.md) → ADR concreta → [PHASE_MAP](PHASE_MAP.md) → referencia especializada aplicable.
