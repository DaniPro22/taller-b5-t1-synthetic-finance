# Empieza aquí

Este es el router documental de `synthfinance`, la base común point-in-time del Taller B5-T1. Las Fases 0–11 están completas. Las ramas individuales deben partir de `v0.1.0-common-base`; el test financiero permanece `sealed_not_evaluated`.

## Primer día

Lee únicamente esta ruta antes de trabajar:

1. [README](../README.md): propósito y estado.
2. [AGENTS](../AGENTS.md): normas operativas.
3. [TEAM_HANDOFF](TEAM_HANDOFF.md): instalación, slot y proceso individual.
4. [GENERATOR_INTERFACE](GENERATOR_INTERFACE.md): contrato generativo 2.0.1.
5. [ADR 0010](DECISIONS/0010-common-base-boundary.md): frontera entre base común y trabajo individual.

La checklist de primer día es offline, no exige credenciales, GPU ni entrenamiento pesado. Antes de entrenar, confirma el slot asignado, el tag común y el bundle de datos compartido.

## Instalación y validación mínima

Con Python 3.11 ejecuta `scripts/bootstrap.ps1` en Windows o `scripts/bootstrap.sh` en Linux/macOS. Ambos reproducen el setup core de CI:

```bash
python -m pip install --requirement requirements-lock.txt
python -m pip install --no-deps --editable .
```

Después de activar `.venv`:

```bash
python -m synthfinance.cli validate-config --json-output
python -m synthfinance.cli doctor --json-output
python -m synthfinance.cli validate-generator-contract
python -m synthfinance.cli validate-downstream-contract --fixture-safe
ruff check .
ruff format --check .
python -m pytest
```

`--fixture-safe` certifica exclusivamente estructura, adapter causal, shapes,
hashes y test sealing con datos sintéticos deterministas; devuelve
`FIXTURE_CONTRACT_CERTIFIED`, no lee artefactos locales y no certifica el dataset
real. Para certificar el dataset local ya materializado se usa explícitamente:

```bash
python -m synthfinance.cli validate-downstream-contract
```

Sin los artefactos reales ese comando falla y nunca conmuta silenciosamente a
fixtures. PyTorch CPU es opcional para los componentes downstream que lo usan:

```bash
python -m pip install torch==2.7.1 --index-url https://download.pytorch.org/whl/cpu
```

Las credenciales se usan solo para regeneraciones live autorizadas.

## Profundidad técnica

Consulta según la tarea, sin obligación de leer todo:

- [METHODOLOGY](METHODOLOGY.md): pregunta científica, decisiones y limitaciones;
- [ARCHITECTURE](ARCHITECTURE.md): componentes y flujo general;
- [DATA_PIPELINE](DATA_PIPELINE.md): fuentes → PIT → panel model-ready;
- [MODELING_PIPELINE](MODELING_PIPELINE.md): transforms → ventanas → generación → downstream;
- [DATA_CONTRACTS](DATA_CONTRACTS.md): tablas, claves y máscaras;
- [PIT_AND_LEAKAGE](PIT_AND_LEAKAGE.md): reglas temporales y gates;
- [DATASET_REGISTRY](DATASET_REGISTRY.md): artefactos certificados y autoridades ejecutables;
- [CONTRIBUTING](CONTRIBUTING.md): flujo de contribución y PR;
- [EXPERIMENT_PROTOCOL](EXPERIMENT_PROTOCOL.md): grid real/sintético, outputs y reglas comparables.

## Estado, roadmap e historia

- [PHASE_MAP](PHASE_MAP.md) conserva el roadmap 0–15 y su propiedad final.
- [COMMON_PHASE_STATUS](COMMON_PHASE_STATUS.md) registra el estado actual.
- [NEXT_ACTION](NEXT_ACTION.md) contiene la única secuencia autorizada.
- [DECISIONS](DECISIONS/README.md) indexa todas las ADR vigentes e históricas.
- [archive](archive/README.md) conserva descubrimiento y validaciones históricas no normativas.

Un integrante no necesita leer `archive/` para implementar su generador. Un revisor puede reconstruir la historia mediante ADR y archive sin convertir esa evidencia en configuración vigente.

## Fuentes de verdad

| Tema | Autoridad |
|---|---|
| normas | `AGENTS.md` |
| decisiones | ADR Accepted |
| valores ejecutables | config, schema o contrato específico |
| transforms model-ready | `configs/data/panel_transforms.yaml` |
| estado | `COMMON_PHASE_STATUS.md` |
| siguiente acción | `NEXT_ACTION.md` |
| explicación técnica | documentos activos anteriores |
| historia | ADR y `docs/archive/` |

La precedencia es ADR Accepted más autoridad ejecutable, después documentación explicativa y, por último, historia. Ante una contradicción, detente y solicita un cambio común; no improvises desde un slot individual.
