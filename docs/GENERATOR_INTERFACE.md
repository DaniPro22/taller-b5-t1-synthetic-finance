# Interfaz generativa común

## Alcance certificado

La Fase 9 congela el límite entre datos comunes y cuatro implementaciones
futuras. No asigna arquitecturas, no entrena modelos y no persiste muestras
sintéticas productivas. El contrato vigente `2.0.1` depende de NumPy y tipos estándar;
PyTorch, TensorFlow y JAX no son dependencias comunes.

Los slots son exactamente `generator_a`, `generator_b`, `generator_c` y
`generator_d`. Todos están en estado `stub`, importan sin frameworks pesados y
lanzan `NotImplementedError` informativo.

## Materialización común

`materialize_windows` recibe el panel transformado y el índice de ventanas de
Fase 7. Interpreta `source_row` mediante el orden canónico estable
`(ticker, decision_date)` que define Fase 7 y verifica hash de origen, bounds,
ticker, split, longitud y features. No regenera índices, imputa, interpola ni
carga test durante fit.

El input inmutable tiene 28 features —15 macro, diez fundamentales y tres
retornos— y hash:

```text
393c3eac8b7955887b2429d6e486c9d13251273df5ddb84a33bd1d67aecdd59f
```

Identificadores, labels, targets, lineage, quality y niveles raw/adjusted de
precio están excluidos.

Las 25 features generadas son las primeras 25 del input —15 macro y diez
fundamentales—, con hash:

```text
8750c1bae3cb9a33d2fddbb5cd5db1f1198bee6fdf033183417764483f1478d6
```

Los tres retornos de mercado son conditioning-only. `F_output` no tiene que
ser igual a `F_input`.

## WindowBatch

Ejes canónicos `[B,T,F]`:

| Campo | Shape/tipo | Regla |
|---|---|---|
| `values` | `[B,T,F] float32` | finito, model-ready |
| `observed_mask` | `[B,T,F] int8` | binario |
| `applicable_mask` | `[B,T,F] int8` | binario y distinto de missing |
| `staleness` | `[B,T,F] float32` | días civiles, no negativo o NaN |
| `event_flags` | `[B,T,F] int8` | pulsos binarios release/filing |
| `timestamps` | `[B,T] datetime64[ns]` | estrictamente crecientes |
| `window_ids`, `ticker`, `sector` | longitud B | identidad y lineage |
| `split` | escalar | un solo split |
| `calendar_id` | escalar | `civil_daily` o `XNYS` |
| `mode` | escalar | causal o bridge |
| `input_feature_names` | 28 | orden del tensor de entrada |
| `conditioning_feature_names` | 28 | canales entregados al modelo |
| `generated_feature_names` | 25 | macro y fundamentales exclusivamente |
| `generated_feature_indices` | 25 | mapping determinista input→output |
| hashes de input/output | SHA-256 | órdenes certificados por separado |
| hashes y lineage | metadata | schema y fuente auditables |

## Salidas

`RawGeneratedBatch` es la única salida propia del modelo. Contiene
`raw_model_values [S,B,T,25] float32`, `sample_seeds [S,B] uint64`, features,
timestamps, ventanas, modo, calendario, hashes y lineage. No exige cuantiles.

La capa común crea `GeneratedBatch`, que distingue:

- `raw_model_values` en espacio model-ready;
- `raw_original_values` en unidades originales y `float64`;
- `projected_original_values` en unidades originales y `float64`;
- `projected_model_values` opcional tras volver a transformar;
- metadata y hashes de proyección, constraints y transforms.

Los cuantiles se derivarán en Fase 13. Una arquitectura no puede aplicar
constraints por su cuenta.

## Modos y calendarios

`causal_nowcast` rechaza anchors futuros y es el único modo downstream.
`bridge_reconstruction` admite extremos conocidos solo para evaluación
retrospectiva.

La rejilla generativa es siempre `civil_daily`. Las 25 variables generadas
pertenecen a esa rejilla. Los tres retornos proceden de XNYS y se incorporan al
conditioning civil exclusivamente con `align_market_to_civil`, un as-of hacia
atrás sobre la última observación válida de cada feature. Tras existir historia
válida, `conditioning_observed_mask=1` también durante un carry; solo
`market_new_observation_flag` vuelve a uno cuando esa feature recibe una
observación válida en la fecha civil. Un missing no avanza el contexto y antes
de la primera observación el valor neutral conserva ambas señales a cero. No se
crean retornos de fin de semana o festivo. El batch mantiene una sola rejilla y
declara el calendario fuente por feature.

El artifact productivo de Fase 7 sigue en XNYS. Fase 10 añadió la
materialización `civil_daily`; el validador de esta interfaz continúa usando
fixtures pequeños y no ejecuta el pipeline productivo.

## Seeds

Seed base `20260731`. `sha256_uint64_big_endian_v1` serializa canónicamente:

```text
base_seed, generator_id, run_id, split, window_id, sample_index
```

Los primeros ocho bytes SHA-256 forman un entero unsigned de 64 bits. `hash()`
de Python está prohibido.

## Runs y checkpoints

Ruta portable:

```text
artifacts/runs/<run_id>/models/<generator_id>/
├── manifest.json
├── config_snapshot.json
├── training_result.json
├── checkpoints/
└── logs/
```

Todo path persistido es relativo. Se rechazan paths absolutos, traversal y
escrituras fuera de `artifacts/runs`.

Cada checkpoint contiene `checkpoint_manifest.json` y payload seguro. Registra
versiones, framework, hashes, splits, seed, modo, calendario, creación y
hash/tamaño de payloads. Se rechazan incompatibilidades, corrupción, traversal
y pickle arbitrario. PyTorch futuro deberá guardar `state_dict`, no el objeto.

## Validación

```powershell
python -m synthfinance.cli validate-generator-contract
```

Usa fixtures y un probe NumPy determinista. Solo produce metadatos ignorados en
`data/processed/models/interface/`; no entrena ni conserva muestras sintéticas.

## Auditoría contractual previa a PR

La auditoría corrigió el contrato inicial `1.0.0`, que imponía por error
`F_output == F_input`. La versión `2.0.0` certifica:

- `F_input=28` y `F_generated=25`;
- tres retornos de mercado exclusivamente como conditioning;
- 15 constraints macro + diez fundamentales + cero de mercado;
- smoke `[2,3,28] → [2,2,3,25]`;
- hashes separados de input y output;
- rejilla generativa civil y alineación causal XNYS→civil.

La instalación desde cero con Python 3.11 y `requirements-lock.txt` resolvió
`numpy==2.4.6`, instaló el paquete editable con `--no-deps` y cargó el contrato
2.0.0 con cuatro slots. El lock ya contenía exactamente esa versión y no
necesitó cambios. En Windows debe usarse una ruta de venv suficientemente corta
para evitar el límite de paths de headers de NumPy.

La versión `2.0.1` supersede exclusivamente la semántica feature-specific del
carry civil: contexto conocido y observación nueva son señales distintas. No
cambia `F_input`, `F_generated`, feature order ni hashes. La compatibilidad de
checkpoint es exacta; 2.0.0 se rechaza bajo runtime 2.0.1.

## Implementación de referencia de Fase 10

`baseline_simple` implementa `BaseSyntheticGenerator` bajo el contrato vigente
2.0.1. Está registrado exclusivamente en `reference_registry`; el registry de
los cuatro slots avanzados sigue conteniendo exactamente `generator_a` a
`generator_d`.

La implementación usa `[B,365,28]` en `civil_daily` y devuelve exclusivamente
`[S,B,365,25]`. Los tres retornos son conditioning. La materialización civil
distingue información conocida, anchors puntuales, aggregates por periodo y
posiciones generables. Los checkpoints usan NPZ sin pickle y el manifest común.
