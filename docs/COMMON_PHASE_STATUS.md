# Estado de la base común

- Fecha: 2026-08-10

```text
current_branch: fix/contract-civil-market-carry
develop_head: aa52d05fc4f692c19ad0c5cf3835d5d7c27e8658
phase_0_11_status: TECHNICALLY_COMPLETE_AND_MERGED
phase_11_status: CLOSED_AND_MERGED
phase_11_pr: 13
phase_11_head: 7151b5e2aec7e521f8250c1b5f5fc9631bfd54c5
phase_11_merge_commit: 33ad162d3c4a697a05dbb98b5e8063dbf9446ad2
phase_11_post_merge_docs_pr: 14
phase_11_post_merge_docs_commit: bb10f1406c3e0b102a4571e7806f1ebe319da478
phase_12_status: NOT_STARTED
phase_12_ownership: INDIVIDUAL
documentation_handoff_pr: 15
documentation_handoff_merge_commit: aa52d05fc4f692c19ad0c5cf3835d5d7c27e8658
documentation_handoff_status: MERGED
carry_contract_debt: CLOSED
carry_contract_closure_scope: CONTRACT_2.0.1_HEAD
carry_contract_classification: PRODUCTIVE_BEHAVIOR_CHANGE
carry_contract_version: 2.0.1
carry_contract_reconciliation_pr: AWAITING_REVIEW_AND_MERGE
common_base_freeze_status: BLOCKED_PENDING_CONTRACT_PR_POST_MERGE_VERIFICATION
test_status: sealed_not_evaluated
```

## Cierre técnico 0–11

- PR #13 fusionó el downstream causal común y cerró la Fase 11.
- PR #14 corrigió el estado documental post-merge.
- Contrato generativo 2.0.1: 28 inputs y 25 outputs con feature schemas invariantes.
- `baseline_simple` certificado.
- `generator_a`–`generator_d` intactos y neutrales.
- Dataset downstream `[B,60,156]` con test sellado.
- Controles incondicionales: `train_mean` para volatilidad y retorno.
- Control económico: `volatility_persistence` para volatilidad.
- Utility probes fijos: TCN c16/lr 0.001 y TCN c32/lr 0.0003.
- Acceso a test: metadata estructural únicamente; cero valores, labels, predicciones, métricas o influencia.

## Frontera aprobada

- Fases 0–11: Common.
- Fase 12: Individual.
- Fase 13: Individual + Integration.
- Fase 14: Integration.
- Fase 15: Release.

La funcionalidad común 0–11 está completa y la PR #15 de gobierno/handoff está fusionada. La remediación contractual clasifica el carry XNYS→`civil_daily` como cambio productivo feature-specific y lo cierra en 2.0.1 en el head de esta PR. El tag `v0.1.0-common-base` no está autorizado hasta fusionar y verificar post-merge esta remediación. La Fase 12 no se ha iniciado.
