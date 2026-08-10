# Handoff a los integrantes

## Objetivo

Este documento permite implementar un generador individual sin modificar la base común. El punto de partida obligatorio es `v0.1.0-common-base` y el mismo bundle privado de datos comunes para los cuatro integrantes.

## Requisitos e instalación reproducible

- Python 3.11.
- Git y entorno virtual independiente.
- Dependencias específicas del framework solo en el extra o entorno del modelo.
- Credenciales propias cuando una regeneración local esté autorizada; nunca compartir `.env`.

```bash
git fetch --tags origin
git switch develop
git pull --ff-only origin develop
```

Setup core normativo:

```powershell
# Windows
.\scripts\bootstrap.ps1
```

```bash
# Linux/macOS
./scripts/bootstrap.sh
```

Los scripts crean `.venv` con Python 3.11 y reproducen los pasos de CI:

```text
python -m pip install --requirement requirements-lock.txt
python -m pip install --no-deps --editable .
```

Tras activar `.venv` —o usando la ruta explícita de su intérprete—, ejecutar:

```bash
python -m synthfinance.cli validate-config --json-output
python -m synthfinance.cli doctor --json-output
python -m ruff check src tests
python -m ruff format --check src tests
python -m pytest
```

Este es el setup core normativo de scripts y CI; no sustituirlo por
`pip install -e ".[dev]"`. El downstream CPU es opcional:

```bash
python -m pip install torch==2.7.1 --index-url https://download.pytorch.org/whl/cpu
```

El contrato generativo puede validarse offline con
`python -m synthfinance.cli validate-generator-contract`. En clean-room y CI,
el contrato downstream se valida con
`python -m synthfinance.cli validate-downstream-contract --fixture-safe`, que
devuelve `FIXTURE_CONTRACT_CERTIFIED` sin datos locales, red, credenciales ni
outputs. No equivale a certificar un dataset: el comando sin el flag conserva
el modo real `DATASET_CERTIFIED`, requiere sus artefactos registrados y falla si
faltan; no existe fallback automático. Las credenciales se necesitan solo para
regeneraciones live autorizadas. No ejecutar descargas ni entrenamientos
pesados como parte del primer día.

## Lectura obligatoria

1. [START_HERE](START_HERE.md).
2. [AGENTS](../AGENTS.md).
3. [ADR 0010](DECISIONS/0010-common-base-boundary.md).
4. [GENERATOR_INTERFACE](GENERATOR_INTERFACE.md) y [ADR 0007](DECISIONS/0007-generator-interface.md).
5. [MODELING_PIPELINE](MODELING_PIPELINE.md) y [PIT_AND_LEAKAGE](PIT_AND_LEAKAGE.md).

## Asignación de slots

`generator_a`–`generator_d` son slots técnicamente neutrales: la base común no
les asigna arquitectura ni owner. El responsable o coordinador humano del
equipo asigna cada slot antes de empezar y registra la reserva en un issue de
coordinación o en la descripción de la primera PR individual.

| Slot | Owner | Architecture | Status |
|---|---|---|---|
| `generator_a` | Unassigned | Undecided | Available |
| `generator_b` | Unassigned | Undecided | Available |
| `generator_c` | Unassigned | Undecided | Available |
| `generator_d` | Unassigned | Undecided | Available |

Esta tabla es coordinación humana, no un contrato ejecutable y no modifica
configs. Nadie debe autoadjudicarse un slot ya reservado ni editar el slot de
otro integrante.

## Crear una rama individual

Partir siempre del tag común. Si el tag no existe todavía, no entrenar un run que se vaya a comparar con el resto.

```bash
git switch --create model/generator-x v0.1.0-common-base
```

Sustituir `generator-x` por el slot asignado. No reutilizar ramas comunes cerradas.

## Fuentes de verdad

- Contrato generativo 2.0.1: `configs/models/common_contract.yaml`.
- Orden y transforms model-ready: `configs/data/panel_transforms.yaml` y transform state certificado.
- Ventanas: `configs/windows/common.yaml`.
- Constraints: `configs/constraints/`.
- Splits: `configs/splits/default.yaml`.
- Downstream: `configs/downstream/`.
- Seeds y schemas: contrato, manifests y documentos especializados.

## Contrato que implementa cada slot

El slot implementa `BaseSyntheticGenerator`:

```text
fit(train_batch, validation_batch, context) -> TrainingResult
sample_raw(conditioning_batch, num_samples, context) -> RawGeneratedBatch
save(checkpoint_dir)
load(checkpoint_dir)
get_capabilities()
get_contract_version()
```

Shapes y semántica:

- input `WindowBatch`: `[B,T,28]`;
- outputs raw/final: `[S,B,T,25]`;
- los 25 outputs son 15 macro + diez fundamentales;
- los tres retornos son conditioning causal y no se generan;
- feature order y hashes son inmutables;
- targets, niveles de precios y metadata quedan fuera de features.

El modelo produce solo raw model-ready. La capa común invierte transforms, aplica constraints y construye `GeneratedBatch` conservando raw/projected.

## Calendarios y modos

- Trayectorias generadas: `civil_daily`.
- Contexto de mercado y decisiones: `XNYS` alineado as-of hacia atrás.
- `causal_nowcast`: obligatorio para downstream y sin anchors futuros.
- `bridge_reconstruction`: evaluación retrospectiva; prohibido para downstream.

No inventar retornos en sesiones no bursátiles ni mezclar calendarios silenciosamente.

## Qué se puede tocar

- el directorio del slot asignado;
- tests específicos del modelo;
- configuración específica nueva del modelo;
- documentación de arquitectura, limitaciones y experimento;
- run directory local e ignorado por Git.

## Qué no se puede tocar

- otro slot;
- contrato 2.0.1, schema u orden de features;
- fuentes, universo, targets, splits, ventanas, transforms, masks o constraints;
- downstream, controles o probes congelados;
- datos fuente y outputs de otro integrante;
- test antes de autorización;
- secretos, rutas personales o datos completos versionados.

Una necesidad de cambio común se plantea como issue. Si se aprueba, se implementa en una PR común independiente y se versiona el contrato cuando sea incompatible.

La remediación contractual 2.0.1 reserva dos señales distintas: contexto válido
conocido (`conditioning_observed_mask`) y observación válida nueva en la fecha
(`market_new_observation_flag`). Un missing no avanza la última observación
válida. Esta semántica no debe corregirse ni reinterpretarse desde un slot
individual. Esta semántica está congelada en `v0.1.0-common-base` y no debe reinterpretarse desde un slot individual.

## Seeds, checkpoints y lineage

- seed base: `20260731`;
- derivación estable SHA-256; no usar `hash()`;
- registrar seed derivada por muestra;
- checkpoint con `checkpoint_manifest.json` y payload seguro del framework;
- PyTorch futuro: `state_dict`, no objeto completo;
- todas las rutas persistidas son relativas al run;
- hashes de config, schema, transforms, constraints, inputs, código y payload;
- `sample_id`, `generator_id`, run, as-of, modo, calendario y lineage siempre presentes.

Save/load con los mismos inputs y seeds debe reproducir exactamente la salida dentro de la tolerancia contractual.

## Datos comunes y protocolo experimental

Git no contiene los datasets procesados completos. Antes de entrenar, cada integrante debe recibir el mismo bundle privado de train/validation y verificar sus SHA-256. Nunca compartir `.env`, cachés ni artefactos financieros de test.

La comparación entre generadores está congelada en [EXPERIMENT_PROTOCOL](EXPERIMENT_PROTOCOL.md): mismos splits, mismo downstream, validation real y el mismo grid 100/0, 75/25, 50/50 y 25/75 real/sintético. El dataset 100 % sintético es opcional. La construcción de mixes se integra una sola vez en Fase 13; no se implementa de forma distinta dentro de cada slot.

## Outputs individuales mínimos

- configuración y snapshot del run;
- manifest y quality report;
- `TrainingResult` y curvas;
- checkpoint y hashes;
- muestras raw/projected con `sample_id`;
- métricas train/validation permitidas;
- tabla de cardinalidades y provenance;
- recursos usados y limitaciones del modelo.

Los ratios no se eligen por slot. Todos siguen el grid común de [EXPERIMENT_PROTOCOL](EXPERIMENT_PROTOCOL.md). No introducir sintético en validation/test.

## Proceso de PR

1. Actualizar la rama desde el punto común autorizado.
2. Ejecutar tests contractuales y específicos.
3. Revisar diff, secretos, datos y rutas.
4. Documentar arquitectura, recursos, seeds, ratios y limitaciones.
5. Abrir PR contra la rama de integración acordada.
6. Solicitar revisión; no hacer merge propio sin política del equipo.

La PR debe demostrar que no cambia la base, no accede a test, no escribe fuera del run y respeta shapes, schemas, constraints y lineage.

## Checklist del primer día

- [ ] Leer los cinco documentos obligatorios.
- [ ] Confirmar el slot asignado y que los otros tres siguen intactos.
- [ ] Crear entorno Python 3.11 e instalación editable.
- [ ] Ejecutar `doctor` y validadores contractuales.
- [ ] Ejecutar la suite sin datos locales ni GPU.
- [ ] Crear rama desde el tag/commit autorizado.
- [ ] Importar el stub y leer sus tests de contrato.
- [ ] Definir por escrito arquitectura, framework y límites, sin editar contratos.
- [ ] Confirmar que test sigue sellado.
- [ ] Acordar la primera PR pequeña del modelo.

Si cualquiera de estos pasos requiere cambiar la base común, detenerse y abrir un issue antes de programar.
