# Estado de la base común

- Fecha: 2026-08-10

```text
current_branch: docs/consolidate-project-history
develop_head: ee2183cbf3e00c175bb1645c29d9d23381eee286
phase_0_11_status: TECHNICALLY_COMPLETE_AND_MERGED
phase_11_status: CLOSED_AND_MERGED
phase_11_pr: 13
phase_12_status: NOT_STARTED
phase_12_ownership: INDIVIDUAL
documentation_handoff_pr: 15
documentation_handoff_status: MERGED
contract_version: 2.0.1
carry_contract_reconciliation_pr: 16
carry_contract_reconciliation_status: CLOSED_AND_MERGED_IN_DEVELOP
documentation_consolidation_program_pr: 3
documentation_consolidation_status: IN_PROGRESS
common_base_freeze_status: NOT_AUTHORIZED_PENDING_PR3_TO_PR6
test_status: sealed_not_evaluated
```

## Base común cerrada funcionalmente

Las Fases 0–11 aportan datos, PIT, targets, transforms, ventanas, constraints, contrato generativo, baseline y downstream comunes. PR #13 cerró la Fase 11, PR #15 aprobó gobierno y handoff, y PR #16 fusionó la reconciliación feature-specific del carry XNYS→`civil_daily` bajo contrato 2.0.1.

Permanecen congelados:

- 28 inputs y 25 outputs generados con feature schemas invariantes;
- tres retornos reales de mercado como contexto no generado;
- `baseline_simple` y los cuatro slots neutrales `generator_a`–`generator_d`;
- downstream `[B,60,156]`, controles y utility probes;
- splits, embargo, transforms, constraints y test `sealed_not_evaluated`.

## Programa pre-release

La funcionalidad está completa, pero el tag profesional aún requiere:

1. PR 3: consolidación documental actual;
2. PR 4: auditoría y eliminación probada de código, scripts, configs y dependencias sin uso;
3. PR 5: racionalización de tests sin pérdida de garantías;
4. PR 6: validación clean-room, handoff y auditoría de release.

Solo después de certificar esa secuencia podrá autorizarse `v0.1.0-common-base`. La Fase 12 individual, mixtures, ratios y generadores continúan fuera de alcance.

Consulta [PHASE_MAP](PHASE_MAP.md) para la propiedad de las Fases 0–15 y [NEXT_ACTION](NEXT_ACTION.md) para la única secuencia autorizada.
