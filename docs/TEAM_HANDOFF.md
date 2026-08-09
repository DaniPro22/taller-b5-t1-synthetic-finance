# Handoff a los integrantes

## Objetivo

Este documento permite implementar un generador individual sin modificar la base común. Antes de empezar, la base debe estar aprobada y, preferentemente, etiquetada como `v0.1.0-common-base`.

## Requisitos e instalación

- Python 3.11.
- Git y entorno virtual independiente.
- Dependencias específicas del framework solo en el extra o entorno del modelo.
- Credenciales propias cuando una regeneración local esté autorizada; nunca compartir `.env`.

```bash
git fetch --tags origin
git switch develop
git pull --ff-only origin develop
python -m venv .venv
python -m pip install --upgrade pip
python -m pip install -e ".[dev]"
python -m synthfinance.cli doctor
python -m synthfinance.cli validate-generator-contract
python -m synthfinance.cli validate-downstream-contract
python -m pytest
```

No ejecutar descargas ni entrenamientos pesados como parte del primer día.

## Lectura obligatoria

1. [START_HERE](START_HERE.md).
2. [AGENTS](../AGENTS.md).
3. [ADR 0010](DECISIONS/0010-common-base-boundary.md).
4. [GENERATOR_INTERFACE](GENERATOR_INTERFACE.md) y [ADR 0007](DECISIONS/0007-generator-interface.md).
5. [CONSTRAINTS](CONSTRAINTS.md), [PIT_AND_LEAKAGE](PIT_AND_LEAKAGE.md) y [DOWNSTREAM_COMMON](DOWNSTREAM_COMMON.md).

## Crear una rama individual

Tras el freeze, partir del tag acordado. Antes del tag, se necesita autorización humana explícita para partir de un commit de `develop`.

```bash
git switch --create model/generator-x v0.1.0-common-base
```

Sustituir `generator-x` por el slot asignado. No reutilizar ramas comunes cerradas.

## Fuentes de verdad

- Contrato generativo 2.0.0: `configs/models/common_contract.yaml`.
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
- contrato 2.0.0, schema u orden de features;
- fuentes, universo, targets, splits, ventanas, transforms, masks o constraints;
- downstream, controles o probes congelados;
- datos fuente y outputs de otro integrante;
- test antes de autorización;
- secretos, rutas personales o datos completos versionados.

Una necesidad de cambio común se plantea como issue. Si se aprueba, se implementa en una PR común independiente y se versiona el contrato cuando sea incompatible.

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

## Outputs individuales mínimos

- configuración y snapshot del run;
- manifest y quality report;
- `TrainingResult` y curvas;
- checkpoint y hashes;
- muestras raw/projected con `sample_id`;
- métricas train/validation permitidas;
- tabla de cardinalidades y provenance;
- documentación de ratios elegidos y recursos usados.

No hay cinco ratios obligatorios. No colapsar muestras ni introducir sintético en validation/test.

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
