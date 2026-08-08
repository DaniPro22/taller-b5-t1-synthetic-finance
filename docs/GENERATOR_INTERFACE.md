# Interfaz generativa común

## Alcance certificado

La Fase 9 congela el límite entre datos comunes y cuatro implementaciones
futuras. No asigna arquitecturas, no entrena modelos y no persiste muestras
sintéticas productivas. El contrato `1.0.0` depende de NumPy y tipos estándar;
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

El orden inmutable tiene 28 features —15 macro, diez fundamentales y tres
retornos— y hash:

```text
393c3eac8b7955887b2429d6e486c9d13251273df5ddb84a33bd1d67aecdd59f
```

Identificadores, labels, targets, lineage, quality y niveles raw/adjusted de
precio están excluidos.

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
| `feature_names` | longitud F | orden inmutable |
| hashes y lineage | metadata | schema y fuente auditables |

## Salidas

`RawGeneratedBatch` es la única salida propia del modelo. Contiene
`raw_model_values [S,B,T,F] float32`, `sample_seeds [S,B] uint64`, features,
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

Cada batch declara un solo calendario. Las trayectorias latentes macro y
fundamentales usan `civil_daily`; mercado y decisiones usan `XNYS`. La
alineación común es as-of hacia atrás. El artifact productivo de Fase 7 es
XNYS; la materialización civil completa queda pendiente y aquí solo se
certifica el contrato con fixtures, sin inventar datos.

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
