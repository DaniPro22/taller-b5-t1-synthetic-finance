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

## Control predictivo y probe de utilidad

`train_mean` permanece como `unconditional_control` y `candidate_grid_winner` de ambas tareas:
mide si un predictor supera una referencia incondicional, pero no usa features y no sirve por sí
solo para comparar una representación original con otra sintética. Para volatilidad,
`volatility_persistence` es el `economic_control` y el mejor benchmark predictivo observado en
validation: RMSE log `0.453081`, frente a `0.708254` de `train_mean` y `0.876094` del probe. Para
retorno, `train_mean` ocupa ambos roles de control. Los probes feature-dependent quedan congelados
a partir de validation real-only, antes de observar cualquier mezcla:

- volatilidad: `causal_tcn_small_c16_lr0.001`;
- retorno: `causal_tcn_small_c32_lr0.0003`.

No son ganadores globales. Son probes fijos de sensibilidad informativa. Ridge no se usa como
probe principal por la extrapolación out-of-time documentada.

Los tres feature sets comparten arquitectura, seeds, mercado real, targets, fechas y estáticas:

| Feature set | Macro/fundamentales | Mercado | `generated_mask` |
|---|---|---|---|
| `market_only` | neutralizados, sin contexto útil | tres retornos reales | 0 |
| `original_macro_fundamentals` | 25 canales originales | tres retornos reales | 0 |
| `synthetic_macro_fundamentals` | sustitución causal de los 25 | tres retornos reales | posiciones generadas |

El mapping se deriva de los nombres del schema congelado. En Fase 12 se calcularán
`utility_delta=synthetic-original`, `utility_improvement=original-synthetic` para métricas donde
menor es mejor y `original_information_delta=original-market_only`. El control `train_mean` se
reportará externamente.

El sanity de validation permuta dentro de cada ticker, sin cruzar splits. La permutación values-only
y la de bloque completo cambian materialmente las predicciones de ambos probes, por lo que quedan
certificados como sensibles. Sensibilidad no equivale a utilidad predictiva: que una permutación
mejore ligeramente validation no es evidencia positiva. La Fase 12 aplicará la misma TCN a original
y sintético y después contrastará ambos contra los dos controles. Las cuatro
interpretaciones admisibles son mejora que supera controles, mejora sin superar `train_mean`,
efecto nulo o degradación.

`volatility_persistence` es el benchmark económico causal no entrenable: calcula RV histórica con
exactamente los últimos 20 retornos propios disponibles dentro de la ventana. Nunca usa retornos
futuros, no pertenece a la rejilla original y no es un utility probe.

El hash semántico del schema es
`713bcfb032beb8c65d97ffeb776a9815a0f67567909d5d9836fd5f362f152690`. Se persiste por
separado del SHA-256 binario del fichero para no confundir contrato con serialización.

La auditoría pre-PR verificó que Ridge mejora train pero extrapola mal por rango efectivo 248/363,
41 columnas constantes, condición numérica alta y cambio de distribución temporal. Los sanity
tests lineal, constante y permutado descartan un bug del solver. La TCN sobreajusta un fixture
determinista, es causal y restaura 24/24 checkpoints; su peor validation es un resultado empírico.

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

## Limitaciones y quality

Las ventanas adyacentes solapan 59 de 60 sesiones (98,333 %). No hay endpoints duplicados, cruces
de split ni endpoints embargados, pero la dependencia entre muestras reduce el tamaño efectivo y
debe considerarse en inferencia estadística.

El quality report publica la cobertura ticker × fundamental. CTRA capex tiene 5 eventos y termina
en 2016-12-31; D capex tiene 41 y termina en 2020-03-31. Se conservan missing, masks y staleness sin
imputación. Manifests y runs incluyen commit, dirty state, package version, implementation ID,
hashes de config/schema/input y un fingerprint del código productivo.

## Ejecución

```bash
python -m synthfinance.cli build-downstream-dataset
python -m synthfinance.cli select-downstream-models
python -m synthfinance.cli validate-downstream-contract
python -m synthfinance.cli audit-downstream-utility
```

Los outputs completos y runs permanecen ignorados. La selección no inicia mezclas ni evaluación
comparativa; ambas quedan para fases posteriores.
