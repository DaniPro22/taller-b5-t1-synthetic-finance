# Estado de la fase común

- Fecha: 2026-08-09

```text
current_branch: develop
develop_head: 33ad162d3c4a697a05dbb98b5e8063dbf9446ad2
phase_11_status: CLOSED_AND_MERGED
phase_11_pr: 13
phase_11_head: 7151b5e2aec7e521f8250c1b5f5fc9631bfd54c5
phase_11_merge_commit: 33ad162d3c4a697a05dbb98b5e8063dbf9446ad2
phase_12_status: NOT_STARTED
test_status: sealed_not_evaluated
```

- PR #13: fusionada; Fase 11 cerrada
- Contrato generativo: `2.0.0`, inalterado
- `baseline_simple`: certificado
- `generator_a`–`generator_d`: stubs intactos
- Fase 11: downstream causal común cerrado y fusionado
- Controles incondicionales: `train_mean` para volatilidad y retorno
- Control económico de volatilidad: `volatility_persistence`
- Probes feature-dependent fijos: TCN seleccionadas con validation real-only
- Test financiero: `sealed_not_evaluated`
- Fase 12: no iniciada y no autorizada

## Resultado de Fase 11

- ADR 0009 `Accepted`.
- Dataset downstream original de 60 sesiones materializado solo para train/validation mediante
  filtro PyArrow previo a Pandas.
- Ventanas: train 26.220, validation 7.896; test registra 11.028 solo como cardinalidad certificada.
- Schema `[B,60,156]`: 28 valores, 103 contextos y 25 `generated_mask`.
- Dos tareas seleccionadas independientemente con nueve candidatos × tres seeds.
- Validation seleccionó `train_mean` para volatilidad (RMSE log equiponderado `0.708254`) y
  retorno (MAE equiponderado `0.084961`); la mayor complejidad no se forzó cuando rindió peor.
- Test sellado: cero acceso a valores/labels y cero predicciones/métricas.
- Adapter sintético causal validado con smoke `baseline_simple`; bridge rechazado.
- Auditoría Ridge/TCN completada: no hay bug de fit/inversión; `train_mean` continúa seleccionado.
- Roles experimentales separados: `train_mean` es ganador de la rejilla y control incondicional;
  `volatility_persistence` es el control económico y mejor benchmark observado de volatilidad;
  las mejores TCN real-only quedan como probes feature-dependent, no como ganadoras globales.
- Sanity de sensibilidad values-only/full-block certificado en validation sin acceder a test.
- Benchmark causal `volatility_persistence` calculado con 20 retornos pasados; no usa futuro.
- La permutación acredita sensibilidad, no utilidad; cualquier mejora accidental de validation no
  se interpreta como evidencia positiva.
- Gates de mercado, panel, ventanas y benchmark calculadas sobre artefactos, no declarativas.
- CTRA capex (5 eventos; 2016-12-31) y D capex (41; 2020-03-31) son warnings sin imputación.
- Manifests y runs incluyen code fingerprint y provenance reproducible.
- Outputs y runs completos locales e ignorados.

## Estado de acceso test

```text
metadata_only_access = true
test_value_access = false
test_label_access = false
test_decision_influence = false
test_status = sealed_not_evaluated
```

## Próxima acción

Revisar y aprobar humanamente el alcance de la Fase 12 antes de implementar las mezclas
real/sintético con los contratos ya congelados. Hasta esa aprobación, mantener el test sellado,
el contrato generativo 2.0.0 y `generator_a`–`generator_d` sin cambios.
