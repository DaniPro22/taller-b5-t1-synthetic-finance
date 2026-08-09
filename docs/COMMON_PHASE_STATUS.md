# Estado de la fase común

- Fecha: 2026-08-08
- Rama: `feature/common-downstream`
- Base: `develop@46d51c494a6ef64c055bb96c703a5001a7bc08fb`
- PR #12: fusionada; Fase 10 cerrada
- Contrato generativo: `2.0.0`, inalterado
- `baseline_simple`: certificado
- `generator_a`–`generator_d`: stubs intactos
- Fase 11: activa; implementación y auditoría pre-PR certificadas localmente, PR todavía no abierta
- Fase 12: no iniciada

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

Abrir y revisar la PR de Fase 11 contra `develop`. Tras CI verde y merge, revisar y autorizar
expresamente la Fase 12 de mezclas real/sintético.
