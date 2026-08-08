# Downstream financiero común

## Contrato congelado

Fase 11 consume el índice certificado de 60 sesiones XNYS, stride 1, sin padding y con endpoint
válido. El panel fuente conserva sus 720 targets inválidos; esos registros pueden aparecer como
contexto pasado dentro del mismo split, pero nunca como endpoint o label.

El tensor dinámico tiene shape `[B,60,156]`:

- 28 valores model-ready (15 macro, 10 fundamentales y tres retornos de mercado);
- 103 máscaras, staleness y event flags congelados por Fase 7;
- 25 `generated_mask`, todos cero en datos originales.

Ticker y sector son covariables estáticas one-hot de 12 y 2 posiciones. El schema exacto y su hash
se persisten en `data/processed/downstream/downstream_feature_schema.json`.

## Tareas y candidatos

| Tarea | Transform de label | Métrica primaria validation |
|---|---|---|
| Volatilidad | `log(max(RV20,1e-8))`, media/std train | RMSE log por ticker y promedio equiponderado |
| Retorno | valor con signo, media/std train | MAE original por ticker y promedio equiponderado |

Cada tarea compara `train_mean`, cuatro Ridge y cuatro TCN, con tres seeds. La TCN usa CPU,
Huber loss y early stopping de validation. Train actualiza parámetros; validation solo selecciona.

La ejecución certificada seleccionó independientemente `train_mean` en ambas tareas: RMSE log de
RV20 `0.708254` y MAE de retorno `0.084961`, siempre como promedio equiponderado de las métricas
por ticker. La tabla completa conserva las 54 ejecuciones; no se sustituyó el resultado por una
arquitectura más compleja.

El schema tiene hash
`713bcfb032beb8c65d97ffeb776a9815a0f67567909d5d9836fd5f362f152690`.

## Test sellado

Los modos son `metadata_only`, `train_only`, `train_validation` y
`authorized_test_evaluation`. El último está deshabilitado. La lectura productiva usa
`pyarrow.dataset` con filtro de split antes de `to_pandas`; el guard vuelve a comprobar los splits
realmente materializados. Tests sentinel fallan ante cualquier intento de tocar test.

Estado certificado esperado:

```text
metadata_only_access=true
test_value_access=false
test_label_access=false
test_decision_influence=false
test_status=sealed_not_evaluated
```

No existen predicciones ni métricas de test en Fase 11.

## Adapter sintético

El adapter acepta únicamente `causal_nowcast` con `generation_as_of_timestamp` y
`max_available_at_used` no posteriores a `decision_timestamp`. Sustituye exactamente los 25
canales generados, preserva los tres retornos reales, labels, máscaras y `sample_id`, y alinea
civil→XNYS exclusivamente as-of hacia atrás. Bridge, runs posteriores al endpoint y colapso de
muestras producen error.

## Ejecución

```bash
python -m synthfinance.cli build-downstream-dataset
python -m synthfinance.cli select-downstream-models
python -m synthfinance.cli validate-downstream-contract
```

Los outputs completos y runs permanecen ignorados. La selección no inicia mezclas ni evaluación
comparativa; ambas quedan para fases posteriores.
