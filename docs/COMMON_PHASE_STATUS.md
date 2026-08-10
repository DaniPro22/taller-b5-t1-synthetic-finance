# Estado de la base común

- Fecha: 2026-08-10

```text
phase_0_11_status: COMPLETE
common_base_status: READY_FOR_TEAM_HANDOFF
contract_version: 2.0.1
input_features: 28
generated_features: 25
input_feature_schema_hash: 393c3eac8b7955887b2429d6e486c9d13251273df5ddb84a33bd1d67aecdd59f
generated_feature_schema_hash: 8750c1bae3cb9a33d2fddbb5cd5db1f1198bee6fdf033183417764483f1478d6
downstream_semantic_schema_hash: 713bcfb032beb8c65d97ffeb776a9815a0f67567909d5d9836fd5f362f152690
phase_12_status: AUTHORIZED_AFTER_COMMON_BASE_TAG
phase_12_ownership: INDIVIDUAL
test_status: sealed_not_evaluated
common_base_tag: v0.1.0-common-base
```

## Qué queda congelado

La base común termina en la Fase 11 e incluye datos PIT, targets, transforms, ventanas, constraints, contrato generativo, `baseline_simple`, cuatro slots neutrales y downstream común. Los tres retornos de mercado son contexto real y nunca output sintético.

El adapter downstream y el contrato generativo comparten la misma identidad contractual de las 25 features generadas (`8750c1ba...8d6`). El schema downstream completo conserva una identidad semántica distinta (`713bcfb0...690`) porque describe los 156 canales materializados.

No se cambia desde un slot individual:

- fuentes, universo, splits o embargo;
- transforms, masks, staleness o constraints;
- feature order, schemas o contrato 2.0.1;
- downstream común;
- política de test sellado.

## Qué empieza ahora

Después de crear/verificar `v0.1.0-common-base`, el equipo asigna `generator_a`–`generator_d` y comienza la Fase 12. Cada integrante implementa únicamente su generador y produce outputs normalizados. El grid común de comparación y las reglas de integración están en [EXPERIMENT_PROTOCOL](EXPERIMENT_PROTOCOL.md).

Los datos procesados completos siguen fuera de Git. Todos los integrantes deben usar el mismo bundle privado de train/validation y verificar sus hashes antes de entrenar.
