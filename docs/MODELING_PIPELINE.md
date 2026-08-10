# Modeling pipeline

This document explains the active modeling path from the certified original panel to the common downstream evaluation surface. It is a navigation and integration reference: exact executable values remain governed by accepted ADRs, component-specific configuration, schemas, and contracts.

Authority precedence is:

1. accepted ADR plus executable component contract/configuration;
2. this explanatory document and the other active references;
3. historical material under `docs/archive/`.

## End-to-end path

```text
original PIT panel
  -> train-only model-ready transforms
  -> certified windows and masks
  -> generator contract (28 inputs -> 25 generated outputs)
  -> raw samples
  -> inverse transforms and common constraint projection
  -> causal synthetic adapter
  -> common 60-session downstream representation
```

The data path preceding this document is described in [DATA_PIPELINE.md](DATA_PIPELINE.md). The normative generator API remains independent in [GENERATOR_INTERFACE.md](GENERATOR_INTERFACE.md), and temporal prohibitions remain in [PIT_AND_LEAKAGE.md](PIT_AND_LEAKAGE.md).

## Model-ready transformations

The executable authority is [`configs/data/panel_transforms.yaml`](../configs/data/panel_transforms.yaml). Transform parameters are fitted with `train` only and then frozen for validation and sealed test data.

- positive stock or level variables use `log1p` where specified;
- signed flows use `asinh` where specified;
- robust centering and scaling use the train median and IQR;
- deterministic fallback rules cover a zero or invalid IQR;
- binary masks and event flags are not scaled as continuous values;
- no new imputation or winsorization is introduced;
- inverse transformation is required before financial constraint projection;
- round-trip behavior and persisted parameter hashes are tested.

The distinction among `conditioning_observed_mask`, `applicable_mask`, `anchor_mask`, aggregate constraint context, and `generation_mask` is intentional. Repeated as-of state is conditioning information, not a sequence of daily official observations.

## Certified windows

Window definitions are governed by [`configs/windows/common.yaml`](../configs/windows/common.yaml), the split contract, and the accepted ADRs.

| Surface | Calendar | Length | Stride | Certified role |
|---|---:|---:|---:|---|
| legacy generative index | XNYS sessions | 252 | 20 sessions | preserved historical artifact; not replaced |
| common generative index | `civil_daily` | 365 civil days | 28 civil days | macro/fundamental generation |
| downstream index | XNYS sessions | 60 | 1 session | common financial tasks |

The certified window counts are:

- legacy 252-session generative index: 1,968 windows (`train` 1,212; `validation` 300; `test` 456);
- civil 365-day generative index: 2,040 windows;
- downstream 60-session index: 45,144 windows (`train` 26,220; `validation` 7,896; `test` 11,028).

All windows use no padding, remain inside one split, and respect the configured embargo. Downstream endpoints require a certified valid target. The 60-session stride-one construction has approximately 98.333% overlap between adjacent windows; this dependence is a documented methodological limitation and must be considered when interpreting uncertainty.

## Masked-daily benchmark

The masked-daily benchmark uses genuinely daily market series and deterministically hides observations under pseudo-weekly, pseudo-monthly, and pseudo-quarterly scenarios. It provides observable reconstruction truth without pretending that low-frequency macro or fundamental data have a daily official truth.

The certified benchmark contains 59,985 rows. Its mask manifest freezes 3,280 unique window/scenario masks and hash `8f4fbd6078970e46c3dde161d428415425fc9dbdb37d6dcfa0ae0e0d561c8cad`. Mask generation is deterministic, split-aware, and protected against target leakage or look-ahead. Exact configuration remains in [`configs/benchmark/masked_daily.yaml`](../configs/benchmark/masked_daily.yaml).

## Constraints and projection

Constraint configuration under [`configs/constraints/`](../configs/constraints/) and the common projection layer are authoritative. Projection operates in original units using `float64` and preserves both raw and projected values.

Daily output semantics are:

- `stock_endpoint`: a latent daily level path with an exact official anchor at its dated endpoint;
- `reference_value`: a latent daily level or state with an official dated reference value, not a daily sum;
- `flow_sum`: daily contributions whose civil-period sum may close to an official aggregate in an authorized bridge context;
- `flow_average`: daily levels whose civil-period average may close to an official aggregate in an authorized bridge context.

Projection does not apply to non-applicable positions, never treats a repeated quarterly as-of value as hundreds of official daily observations, and never hides a violation through silent clipping. `capex` remains a signed flow. Implied liabilities may be checked diagnostically from assets and equity, but liabilities are not an independently generated feature.

`bridge_reconstruction` may use both permitted endpoints or period aggregates for retrospective reconstruction and constraint evaluation. `causal_nowcast` may use only information available at its decision timestamp. Bridge output is prohibited from downstream use.

## Generator contract 2.0.1

The executable contract is [`configs/models/common_contract.yaml`](../configs/models/common_contract.yaml), version `2.0.1`.

- `WindowBatch`: `[B, T, 28]`;
- `RawGeneratedBatch`: `[S, B, T, 25]`;
- `GeneratedBatch`: `[S, B, T, 25]`;
- 15 macro plus 10 fundamental variables are generated;
- own-company, SPY, and sector-ETF returns are conditioning-only and are never generated or projected.

The feature order is frozen by these semantic schema hashes:

- input: `393c3eac8b7955887b2429d6e486c9d13251273df5ddb84a33bd1d67aecdd59f`;
- generated: `8750c1bae3cb9a33d2fddbb5cd5db1f1198bee6fdf033183417764483f1478d6`.

For each market-return feature on the civil grid, conditioning is known only after a valid observation for that feature exists. A valid current observation sets the conditioning mask and `market_new_observation_flag`; a later civil day may carry the last valid value as known context while the new-observation flag remains zero. Missing rows do not advance the last valid observation or reset staleness. Before the first valid observation, the neutral model-ready value is not marked known. This feature-specific reconciliation is the observable contract change from 2.0.0 to 2.0.1.

Because the observable masking semantics changed, checkpoints declaring contract 2.0.0 are rejected under runtime 2.0.1. They are not silently migrated or relabeled.

## Common simple baseline

`baseline_simple` is a deliberately small, NumPy-based reference generator in a registry separate from the four neutral advanced-generator slots. It proves the common pipeline without competing with individual architectures.

- train-only official events are deduplicated before estimating dynamics;
- stocks and reference values use consecutive official anchors;
- flows use complete official train periods rather than repeated panel states;
- fundamental fallbacks follow ticker-feature, then sector-feature, then global-feature;
- truly constant features receive zero innovation with an explicit warning;
- validation selects only a noise multiplier from the frozen grid;
- the baseline emits `raw_model_values`; inversion and financial projection are common-layer responsibilities;
- save/load uses pickle-free NPZ parameters and deterministic NumPy PCG64 seeds.

The historical calibration selected multiplier `4.0` at the upper edge of its one-time expanded grid; this is a frozen validation result, not permission for model-specific retuning. Detailed audit evidence is retained in [PIPELINE_VALIDATION_HISTORY.md](archive/PIPELINE_VALIDATION_HISTORY.md).

## Common downstream

The downstream tensor is `[B, 60, 156]`: 28 model-ready values, 103 permitted mask/staleness/event channels, and 25 `generated_mask` channels. Targets and metadata remain outside the tensor.

The two separate tasks use certified Phase 5 targets:

- future realized volatility over 20 XNYS sessions, trained in standardized log-RV20 space;
- future total return over 20 XNYS sessions, trained in standardized signed-return space.

Frozen evaluation roles are:

| Role | Volatility | Return |
|---|---|---|
| candidate-grid winner / unconditional control | `train_mean` | `train_mean` |
| economic control | `volatility_persistence` | `train_mean` |
| fixed feature-dependent utility probe | `causal_tcn_small_c16_lr0.001` | `causal_tcn_small_c32_lr0.0003` |

The utility probes were selected once using real-only train/validation data before synthetic comparison. Feature sensitivity shows that a probe responds to the replaceable block; it is not evidence that synthetic data improve predictive utility.

The three contracted feature sets are `market_only`, `original_macro_fundamentals`, and `synthetic_macro_fundamentals`. The synthetic adapter may replace exactly the 25 macro/fundamental channels, derives their positions from the frozen schema, preserves all three real market returns and the real targets, and retains `sample_id`, generator lineage, and causal timestamps. It rejects `bridge_reconstruction`, post-decision generation, incompatible schemas, missing sample identity, target mutation, market-return replacement, and sample collapse.

Architecture selection and scalers use original train/validation data only. Financial test values and labels remain inaccessible, no test predictions or metrics exist, and the active status is `sealed_not_evaluated`.

## Reproducibility and validation

The common seed is `20260731`, with stable SHA-256 derivation and component-specific seed inputs. Manifests record configuration, schema, inputs, Git identity, code fingerprint, splits, modes, and lineage. Generated datasets, checkpoints, and local run outputs remain ignored by Git.

Useful non-training validation commands are:

```bash
python -m synthfinance.cli validate-config
python -m synthfinance.cli validate-generator-contract
python -m synthfinance.cli validate-downstream-contract --fixture-safe
python -m pytest
ruff check .
ruff format --check .
pre-commit run --all-files
```

El modo `--fixture-safe` devuelve `FIXTURE_CONTRACT_CERTIFIED`: certifica la
estructura downstream, el adapter causal y el sellado del test sin leer ni
escribir datasets. La certificación `DATASET_CERTIFIED` del dataset real se
ejecuta sin el flag y requiere los artefactos locales configurados; ambos modos
son explícitos y no existe fallback.

Individual generator work starts from `v0.1.0-common-base` and follows [TEAM_HANDOFF](TEAM_HANDOFF.md) plus [EXPERIMENT_PROTOCOL](EXPERIMENT_PROTOCOL.md).
