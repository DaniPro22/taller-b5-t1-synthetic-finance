# Estado de la base común

- Fecha: 2026-08-09

```text
current_branch: docs/common-base-governance
develop_head: bb10f1406c3e0b102a4571e7806f1ebe319da478
phase_0_11_status: TECHNICALLY_COMPLETE_AND_MERGED
phase_11_status: CLOSED_AND_MERGED
phase_11_pr: 13
phase_11_head: 7151b5e2aec7e521f8250c1b5f5fc9631bfd54c5
phase_11_merge_commit: 33ad162d3c4a697a05dbb98b5e8063dbf9446ad2
phase_11_post_merge_docs_pr: 14
phase_11_post_merge_docs_commit: bb10f1406c3e0b102a4571e7806f1ebe319da478
phase_12_status: NOT_STARTED
phase_12_ownership: INDIVIDUAL
documentation_handoff_status: IN_REVIEW_PR_15
carry_contract_debt: OPEN
carry_contract_version_during_pr15: 2.0.0
carry_contract_version_decision: PENDING_2.0.0_ERRATA_OR_2.0.1
carry_contract_reconciliation_pr: REQUIRED_BEFORE_TAG
common_base_freeze_status: BLOCKED_BY_PR15_AND_CARRY_CONTRACT_DEBT
test_status: sealed_not_evaluated
```

## Cierre técnico 0–11

- PR #13 fusionó el downstream causal común y cerró la Fase 11.
- PR #14 corrigió el estado documental post-merge.
- Contrato generativo 2.0.0 intacto: 28 inputs y 25 outputs.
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

La funcionalidad común 0–11 está completa. El handoff documental continúa en revisión mediante la PR #15. La deuda contractual pre-release del carry XNYS→`civil_daily` sigue abierta: esta PR no cambia implementación ni contrato ejecutable, y una PR contractual mínima posterior decidirá entre una errata compatible 2.0.0 y una versión 2.0.1. El tag `v0.1.0-common-base` no está autorizado mientras esa deuda siga abierta. La Fase 12 no se ha iniciado.
