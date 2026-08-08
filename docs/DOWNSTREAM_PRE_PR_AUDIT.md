# Auditoría pre-PR de Fase 11

Fecha: 2026-08-08. Rama auditada: `feature/common-downstream`. La auditoría no materializa
features ni labels de test y no calcula predicciones o métricas de test.

## Complejidad y consumidores

| Módulo | Finalidad | Consumidor productivo / CLI | Tests | Decisión |
|---|---|---|---|---|
| `contracts.py` | guard central, schema y transforms de labels | las tres rutas CLI downstream | contract, dataset, evaluation | conservar |
| `dataset.py` | lectura PyArrow filtrada y ventanas de 60 sesiones | build/select/validate | dataset y sentinel de selección | eliminar copia de grupos, iterador y fecha duplicada |
| `features.py` | resúmenes y scaler train-only de Ridge | selección | features | conservar; corregir identificación de constantes |
| `models.py` | train mean, Ridge y TCN congelados | selección | modelos y checkpoints | eliminar guarda sin consumidor; conservar save/load contractual |
| `trainer.py` | protocolo de fit y selección independiente | `select-downstream-models` | trainer/modelos | conservar; añadir diagnósticos observables |
| `evaluation.py` | métricas equiponderadas por ticker | selección | evaluation | conservar; fallar ante no finitos/overflow |
| `pipeline.py` | orquestación, manifests y adapter sintético | las tres rutas CLI | pipeline | conservar; cablear guardas en el entry point real |
| `storage.py` | única barrera de escritura de test | pipeline y runs | contract/pipeline | conservar; no es wrapper opcional |

Se eliminaron `DownstreamWindowStore.iter_records`, la copia `_groups`, `WindowRecord.decision_date`
y `assert_fit_splits`; no tenían consumidores productivos. `save_tcn`/`load_tcn` se conservan aunque
su consumidor actual sea contractual, porque save/load es un requisito congelado de Fase 11. No se
encontró código de mezclas, reporting comparativo ni Fase 12/13.

Antes de la auditoría había 1.541 líneas productivas downstream y 282 líneas en
`test_downstream_*.py`; después hay 1.898 y 529, respectivamente. No se eliminó ni fusionó ningún
archivo completo porque todos tienen consumidores productivos o contractuales. El aumento neto
de 357 líneas productivas y 247 líneas de tests corresponde a gates computadas, provenance,
diagnósticos y pruebas adversariales exigidos, no a nuevas arquitecturas o abstracciones
anticipadas. Los cuatro miembros muertos enumerados arriba sí fueron eliminados y no dejaron
consumidores rotos.

## Schema de 156 canales

| category | channel_count | first_channel | last_channel | dtype | scaled |
|---|---:|---|---|---|---|
| model-ready values | 28 | `macro_initial_jobless_claims__scaled` | `market_sector_etf_log_return__scaled` | float32 | sí, upstream |
| observed mask | 28 | `fundamental_assets__observed_mask` | `market_spy_log_return__observed_mask` | float32 binario | no |
| applicable mask | 25 | `fundamental_assets__applicable_mask` | `macro_working_natural_gas_storage__applicable_mask` | float32 binario | no |
| staleness | 25 | `fundamental_assets__staleness_calendar_days` | `macro_working_natural_gas_storage__staleness_calendar_days` | float32 | no |
| release flag | 15 | `macro_average_retail_electricity_price__release_flag` | `macro_working_natural_gas_storage__release_flag` | float32 binario | no |
| filing flag | 10 | `fundamental_assets__filing_flag` | `fundamental_revenue__filing_flag` | float32 binario | no |
| market-new flag | 0 | — | — | float32 binario | no |
| generated mask | 25 | `macro_initial_jobless_claims__generated_mask` | `fundamental_capex__generated_mask` | float32 binario | no |

Total: 28 values + 103 contextos + 25 generated masks = 156. El schema no contiene targets,
precios en nivel, metadata, lineage, `generator_id`, `run_id` ni `sample_id`. Para original,
`generated_mask=0`. La gate computada confirma máscaras binarias y staleness cero cuando
`applicable_mask=0`.

`713bcfb032beb8c65d97ffeb776a9815a0f67567909d5d9836fd5f362f152690` es el
`semantic_schema_hash`: cubre versión y orden exacto de los 156 canales. El antiguo
`c1a89f8db5e7d8fceaf2345ca000fc5985ccc17f80036815e51708452fdd934a` era el SHA-256
binario del JSON anterior. Se persisten ahora nombres inequívocos:
`semantic_schema_hash` y `schema_file_sha256`. El último cambia si cambia la serialización; el
primero no cambia por whitespace y sí cambia por orden o semántica.

La auditoría final detectó además que Windows podía convertir LF a CRLF al escribir el JSON: el
contenido semántico seguía siendo correcto, pero el SHA calculado antes de escribir no coincidía
con los bytes físicos. El escritor común fija ahora LF en todas las plataformas y un test compara
los bytes exactos; por tanto, `schema_file_sha256` coincide con el archivo realmente persistido.

## Train mean

El modelo se ajusta al target estandarizado usando solo train. Como el estandarizado tiene media
cero de train, su predicción interna es aproximadamente cero; la inversa recupera el promedio
geométrico de `log(RV20)` para volatilidad (`0.2021287761`) y la media train del retorno
(`0.0086134673`). Validation no interviene en fit.

| Tarea | Train MAE | Train RMSE | Train R² | Validation MAE | Validation RMSE | Validation R² | Primaria |
|---|---:|---:|---:|---:|---:|---:|---:|
| volatilidad | 0.082744 | 0.113105 | -0.493026 | 0.205273 | 0.337703 | -0.468847 | RMSE log 0.708254 |
| retorno | 0.048858 | 0.062959 | -0.004367 | 0.084961 | 0.123237 | -0.004003 | MAE 0.084961 |

Spearman de una predicción constante se define como 0. R² se define como 0 para grupos de
varianza numéricamente nula. Todas las métricas se calculan primero por ticker y después se
promedian equiponderando los 12 tickers.

## Ridge

Los 349 resúmenes dinámicos se ajustan con train y se concatenan con 14 one-hot sin escalar. Hay
363 columnas, 41 constantes, rango centrado 248, cero no finitos y máximo absoluto estandarizado
351,304 al incluir validation. El solver centra `X` e `y`, no regulariza el intercepto y resuelve
la ecuación Ridge en float64. No refit de scalers ocurre en validation.

### Volatilidad

| alpha | train MAE/RMSE/R² | validation MAE/RMSE/R² | pred val min/p50/p99/max | ‖coef‖ | intercept | condition number |
|---:|---|---|---|---:|---:|---:|
| 0.01 | .041985/.062787/.511158 | 1.976498/14.568781/-10098.287 | 7.2e-8/.027111/.939049/1655.593 | 22.810 | -3.10e-8 | 1.695e8 |
| 0.1 | .042004/.062820/.510966 | 1.025620/5.927772/-1555.127 | 1.4e-7/.027653/.932344/648.718 | 9.231 | -1.37e-10 | 1.695e7 |
| 1 | .042044/.062864/.510523 | .410627/.748103/-9.210 | 9.6e-8/.035304/.995088/25.824 | 5.876 | 2.99e-11 | 1.695e6 |
| 10 | .042264/.063239/.505515 | .384699/.681867/-6.975 | 1.2e-7/.062298/1.144655/20.727 | 3.279 | 2.21e-12 | 1.695e5 |

### Retorno

| alpha | train MAE/RMSE/R² | validation MAE/RMSE/R² | pred val min/p50/p99/max | ‖coef‖ | intercept | condition number |
|---:|---|---|---|---:|---:|---:|
| 0.01 | .040767/.052952/.262089 | .313775/.518219/-27.143 | -9.522/.062104/1.655327/2.324 | 54.710 | -5.79e-9 | 1.695e8 |
| 0.1 | .040825/.053039/.260864 | .276720/.448395/-20.062 | -9.119/.059856/1.645591/2.330 | 19.481 | -1.26e-9 | 1.695e7 |
| 1 | .040908/.053129/.259359 | .266437/.422716/-18.961 | -5.931/.047405/1.611618/2.219 | 8.739 | -8.91e-11 | 1.695e6 |
| 10 | .041104/.053325/.256363 | .262491/.405182/-18.899 | -1.776/.036097/1.506116/2.010 | 4.251 | -2.20e-12 | 1.695e5 |

El deterioro se explica por colinealidad y extrapolación temporal: Ridge mejora train, pero los
resúmenes desplazados de validation amplifican coeficientes inestables. No es un bug del solver o
de inversión. Tests independientes prueban relación lineal, target constante, inversión de escala
y degradación al permutar labels. Se conserva la rejilla y gana train mean.

## TCN

La convolución hace padding solo a la izquierda, usa dilations `[1,2]`, último estado, one-hot de
ticker/sector, Huber, AdamW, weight decay y dropout 0.1 solo durante train. Early stopping usa
validation y restaura el mejor estado; 24/24 restauraciones fueron verificadas. No hay dropout en
inferencia. Grad norms inicial/final son positivos en todas las corridas.

| Tarea/config | loss train inicial→final | best epoch medio | loss validation best | pred validation media±std | rango |
|---|---|---:|---:|---|---|
| vol c16 lr3e-4 | 1.085→.253 | 3.00 | 1.268 | .288±.376 | .0248…7.979 |
| vol c16 lr1e-3 | .667→.225 | 2.67 | 1.117 | .632±1.673 | .0713…22.708 |
| vol c32 lr3e-4 | .968→.252 | 2.33 | 1.387 | 7.705±55.119 | .0238…1113.534 |
| vol c32 lr1e-3 | .759→.210 | 8.33 | 1.230 | .474±.815 | .0436…8.355 |
| ret c16 lr3e-4 | 1.219→.370 | 4.00 | 1.456 | -.031±.128 | -.775….393 |
| ret c16 lr1e-3 | .789→.369 | 1.67 | 1.244 | .009±.099 | -.453….451 |
| ret c32 lr3e-4 | 1.241→.368 | 3.67 | 1.176 | -.005±.080 | -.412….595 |
| ret c32 lr1e-3 | .825→.368 | 1.33 | 1.287 | -.028±.090 | -.476….462 |

Un sanity test con 48 ventanas deterministas reduce Huber loss por debajo del 10 % de su valor
inicial y de 0,02. Otro test modifica posiciones futuras y demuestra igualdad exacta de todas las
representaciones anteriores. El fracaso frente a train mean es empírico, no de implementación.

## Solapamiento y test sellado

Stride 1 y lookback 60 implican 59/60 = 98,333 % de solapamiento entre ventanas adyacentes. No
hay endpoint duplicado, ventana compartida train/validation, cruce de split ni endpoint en embargo.
El alto solapamiento reduce independencia efectiva y se declara como limitación metodológica; no
se cambian stride ni splits.

La lectura usa `pyarrow.dataset` con predicate pushdown antes de Pandas. El sentinel de integración
ejecuta una selección train mean completa sobre un Parquet que también contiene test y permanece
frío. El guard central valida argumentos y filas materializadas en dataset, scaler, transform de
label, fit, selección, evaluación y storage. Estado:

```text
metadata_only_access = true
test_value_access = false
test_label_access = false
test_decision_influence = false
test_status = sealed_not_evaluated
```

## Adapter, gates y trazabilidad

El único entry point productivo del adapter valida automáticamente `causal_nowcast`, timestamps,
orden/hash de las 25 features, `sample_id`, lineage y shapes. Sustituye solo 25 canales, conserva
los tres retornos y ambos labels, y devuelve una muestra por `sample_id`. Bridge, schema distinto,
retorno dentro del output, muestra sin ID o timestamp futuro fallan antes de adaptar.

Las afirmaciones decorativas de mercado, panel, ventanas y benchmark se sustituyeron por conteos:
filas/valores alterados, imputación, cambios sin evento, columnas de fases futuras, cruces, embargo,
truth visible, máscaras de calendario y retornos en frontera. Cada gate se persiste y lanza una
excepción si no es cero; fixtures adversariales fuerzan cada familia de fallo.

Manifests y runs registran `git_commit`, `git_dirty`, `package_version`, `implementation_id`,
`config_hash`, `schema_hash`, `input_manifest_hash` y `code_fingerprint`. El fingerprint cubre una
lista explícita de fuentes productivas: cambiar código relevante cambia la identidad; docs y
outputs locales no. La infraestructura se aplica también a `baseline_simple` sin cambiar su
algoritmo. El baseline no materializa test al revalidarse en Fase 11.

## Cobertura fundamental

El quality report contiene 120 filas ticker × feature sobre train/validation. Umbral visible, no
bloqueante: menos de 20 eventos. Se conservan además warnings explícitos:

| ticker | feature | eventos | último period_end | política |
|---|---|---:|---|---|
| CTRA | capex | 5 | 2016-12-31 | masks/staleness, sin imputación |
| D | capex | 41 | 2020-03-31 | masks/staleness, sin imputación |

La clave lógica de `fundamental_observations_pit` queda alineada con el contrato de seis campos:
`(ticker,cik,feature_id,period_end,available_at_ts,accession_number)`. Dos periodos distintos en el
mismo filing ya no producen un falso duplicado.

## Hallazgos diferidos no bloqueantes

Quedan `deferred_to_phase_15`: extra opcional scikit-learn sin uso, limpieza de runs históricos,
timestamp naive solo para bucketing, ADR 0002 aún Proposed y segunda barrera embebida del manifest
benchmark. Ninguno afecta la selección o el sellado de test de Fase 11.
