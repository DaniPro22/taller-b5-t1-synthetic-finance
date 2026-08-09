# Empieza aquí

## Qué es este repositorio

`synthfinance` es la base reproducible y point-in-time del Taller B5-T1 para comparar métodos de generación de series macroeconómicas y fundamentales en un problema financiero Energy–Utilities. Incluye datos y contratos comunes, un baseline generativo simple y un downstream financiero congelado; no incluye las implementaciones individuales de los cuatro slots avanzados.

## Estado actual

- Fases 0–11: base común técnicamente completada y fusionada en `develop`.
- PR #13: cierre técnico de la Fase 11.
- PR #14: remediación documental post-merge.
- Fase 12: no iniciada; corresponde a trabajo individual.
- Test financiero: `sealed_not_evaluated`.
- Contrato generativo: 2.0.0.
- Freeze/tag `v0.1.0-common-base`: pendiente.

El detalle operativo está en [COMMON_PHASE_STATUS](COMMON_PHASE_STATUS.md); la única acción autorizada está en [NEXT_ACTION](NEXT_ACTION.md).

## Ruta de lectura

1. [README](../README.md): visión breve e instalación.
2. [AGENTS](../AGENTS.md): normas operativas y límites.
3. [PHASE_MAP](PHASE_MAP.md): historia 0–15 y propiedad de cada fase.
4. [METHODOLOGY](METHODOLOGY.md): diseño científico y financiero.
5. [ARCHITECTURE](ARCHITECTURE.md) y [DATA_CONTRACTS](DATA_CONTRACTS.md): componentes y schemas.
6. [DATASET_REGISTRY](DATASET_REGISTRY.md): datasets certificados.
7. [GENERATOR_INTERFACE](GENERATOR_INTERFACE.md): contrato 2.0.0.
8. [CONSTRAINTS](CONSTRAINTS.md) y [PIT_AND_LEAKAGE](PIT_AND_LEAKAGE.md): reglas de proyección y temporalidad.
9. [DOWNSTREAM_COMMON](DOWNSTREAM_COMMON.md): evaluación financiera común.
10. [TEAM_HANDOFF](TEAM_HANDOFF.md): trabajo de cada integrante.
11. [Índice de ADR](DECISIONS/README.md): decisiones vigentes e históricas.

## Instalación y comprobación mínima

Python soportado: 3.11.

```bash
python -m venv .venv
python -m pip install --upgrade pip
python -m pip install -e ".[dev]"
python -m synthfinance.cli doctor
python -m synthfinance.cli validate-config
python -m synthfinance.cli validate-generator-contract
python -m synthfinance.cli validate-downstream-contract
python -m pytest
```

La TCN downstream requiere el extra reproducible de CPU:

```bash
python -m pip install -e ".[dev,downstream]"
```

Estos comandos validan entorno y contratos. No implican autorización para entrenar modelos, generar datos o evaluar test.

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
