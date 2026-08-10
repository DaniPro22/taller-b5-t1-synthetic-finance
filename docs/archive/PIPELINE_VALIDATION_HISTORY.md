# Historia de validación del pipeline

Este documento conserva hallazgos y correcciones que justifican el estado
certificado. No reemplaza tests, ADR, configs ni contratos ejecutables. Para el
flujo vigente, consulte [MODELING_PIPELINE](../MODELING_PIPELINE.md).

## Auditoría de constraints — Fase 8

El registry se comparó contra los IDs, unidades, tipos y transforms congelados.
El resultado fue exhaustivo: 15/15 variables macro y 10/10 fundamentales, cero
sustituciones y cero tolerancias derivadas de validation/test.

La tolerancia usa:

```text
abs_tol + rel_tol * max(1, abs(anchor))
```

| Familia | Variables | Constraints | Tolerancia característica |
|---|---:|---|---|
| Macro | 15 | stock endpoint, reference, flow sum/average | `abs_tol` 0,0005 o 0,5; `rel_tol=1e-10` |
| Fundamentales | 10 | seis stock endpoint y cuatro flow sum | `abs_tol=0,5 USD`; `rel_tol=1e-12` |

Mappings macro relevantes:

- stocks: crude stocks y gas storage;
- flow sums: claims, dry gas production, retail electricity sales y net
  generation;
- flow averages: real GDP, crude production y average electricity price;
- reference values: CPI, industrial production, payrolls, energy PPI,
  industrial production Utilities y Utilities value-added share.

Los fundamentales assets, equity, cash, long-term debt, current assets y
current liabilities son `stock_endpoint`. Revenue, net income, operating cash
flow y capex son `flow_sum`. Equity, net income, OCF y capex admiten signo según
su contrato; capex negativo se preserva.

`implied_liabilities = assets - equity` quedó solo como diagnóstico cuando
ambos componentes están observados y aplicables. No es feature, no modifica
assets/equity y no convierte la identidad contable incompleta en restricción
tautológica. La política vigente está en ADR 0006 y `configs/constraints/`.

## Auditoría correctiva de transforms y benchmark — Fase 7

### CTRA × operating cash flow

El panel diario repetía estados entre filings. CTRA–OCF tenía 2.183 filas
observadas de train, pero solo 17 valores y 17 publicaciones distintas; un
valor permanecía 1.197 sesiones. IQR y MAD ponderados por filas eran cero sin
que la feature fuese constante.

La corrección introdujo la jerarquía IQR diario → MAD escalado → IQR de valores
únicos → escala 1 solo si no existe dispersión real. CTRA–OCF quedó:

```text
transform=asinh
median=19.372245951277566
fallback=unique_value_iqr
scale=0.7353047514434969
constant_feature=false
```

### Cardinalidad del benchmark

El mercado contenía `15 × 4.039 = 60.585` filas. El embargo retiró 20 sesiones
al inicio de validation y 20 al inicio de test para 15 símbolos:

```text
60.585 - (40 * 15) = 59.985 filas benchmark
```

| Split | Filas | Primer retorno sin verdad |
|---|---:|---:|
| Train | 33.960 | 15 |
| Validation | 11.055 | 15 |
| Test | 14.970 | 15 |

Las 45 filas sin retorno se conservaron con mask cero. No eran un error de
cardinalidad.

### Round-trip float32

El control original medía el error antes de persistir `float32`. El gate se
movió al valor realmente escrito y separó error absoluto, relativo y ratio de
tolerancia:

```text
abs(error) <= 1e-5 + 5e-6 * abs(original)
```

El máximo absoluto certificado fue 7.216,61 USD para DVN net income, pero su
error relativo fue `2,005e-6` y pasó con ratio 0,401. No cambiaron splits,
features, ventanas ni máscaras. ADR 0005 conserva la decisión final.

## Benchmark diario enmascarado

Las reglas pseudo-weekly, pseudo-monthly y pseudo-quarterly conservaron la
última sesión de cada periodo. El input oculto usa valor neutral/mask cero y la
verdad vive en un artefacto separado. No hay interpolación ni forward-fill.

| Máscara | Train visibles/total | Validation | Test |
|---|---:|---:|---:|
| Weekly | 7.050/33.960 | 2.295/11.055 | 3.120/14.970 |
| Monthly | 1.620/33.960 | 525/11.055 | 720/14.970 |
| Quarterly | 540/33.960 | 180/11.055 | 255/14.970 |

El manifest de test congelado tuvo identidad
`64b652e6316806e082fea737d6147cd915e4e9c68d07d20060b4c8737029fbc9`.
Se conserva como evidencia histórica; test financiero sigue sellado.

## Auditoría del baseline simple — Fase 10

La rejilla inicial de multiplicador de ruido terminaba en 2,0 y la NLL seguía
descendiendo materialmente. Una ampliación única añadió 2,5, 3,0 y 4,0.

```text
predictive_scale = max(
  innovation_scale_daily * sqrt(horizon_calendar_days) * multiplier,
  1e-6
)
NLL = 0.5 * (
  log(2*pi) + log(predictive_scale**2)
  + residual_model_ready**2 / predictive_scale**2
)
```

El residual estaba en espacio model-ready tras transform y scaler train-only;
la propagación `sqrt(horizon_calendar_days)` asumía innovaciones diarias
independientes. El JSON conservó los 2.269 eventos de validation y el desempate
eligió el multiplicador menor.

| Mult. | NLL total | Macro | Fundamentals | Stock endpoint | Flow sum | Flow average | Reference |
|---:|---:|---:|---:|---:|---:|---:|---:|
| 0,25 | 14.152.599,825 | 7.035,502 | 14.145.564,323 | 14.095.068,751 | 50.683,340 | 464,937 | 6.382,798 |
| 0,50 | 3.538.147,442 | 1.757,711 | 3.536.389,730 | 3.523.765,872 | 12.670,202 | 115,924 | 1.595,444 |
| 0,75 | 1.572.508,389 | 780,462 | 1.571.727,926 | 1.566.117,330 | 5.630,821 | 51,317 | 708,921 |
| 1,00 | 884.534,866 | 438,487 | 884.096,378 | 880.940,413 | 3.167,085 | 28,717 | 398,650 |
| 1,25 | 566.101,497 | 280,241 | 565.821,256 | 563.801,428 | 2.026,757 | 18,265 | 255,047 |
| 1,50 | 393.125,406 | 194,306 | 392.931,101 | 391.528,429 | 1.407,339 | 12,593 | 177,045 |
| 2,00 | 221.132,242 | 108,905 | 221.023,337 | 220.234,308 | 791,475 | 6,963 | 99,495 |
| 2,50 | 141.524,067 | 69,415 | 141.454,651 | 140.949,646 | 506,447 | 4,365 | 63,609 |
| 3,00 | 98.280,181 | 47,990 | 98.232,190 | 97.881,465 | 351,637 | 2,959 | 44,120 |
| 4,00 | 55.282,105 | 26,733 | 55.255,372 | 55.058,042 | 197,741 | 1,571 | 24,751 |

4,0 siguió siendo óptimo de borde y se etiquetó
`boundary_selected_after_single_expansion`, no mínimo interior. De 2.269
eventos de validation, 1.136 eran stock, 736 flow sum, 205 flow average y 192
reference value. Stock endpoint aportó 99,595 % de la suma NLL; deuda de HAL y
equity de OXY explicaron la cola extrema. Los eventos eran filings oficiales
únicos, no repeticiones as-of, y no se recortaron.

El descenso entre 1,5 y 2,0 fue 43,75 %, por lo que la rejilla no estaba en una
meseta. En 4,0, fundamentales aportó 99,952 % de la NLL. Para
`stock_endpoint`, la mediana fue -0,394, p95 89,451, p99 809,029 y máximo
60.531.242,630. `long_term_debt` explicó 90,933 % y `equity`, 8,646 %. HAL
pasó de deuda 10.316 a 1.500 millones USD entre 2019-Q4 y 2020-Q1 y volvió a
9.132 millones en 2020-Q4; OXY registró equity -172 millones en 2018-Q4 entre
valores cercanos a 21.000 millones. La evidencia confirmó shocks oficiales,
no duplicados ni restatements usados como horizontes.

El baseline quedó certificado como smoke/reference baseline reproducible, no
como modelo competitivo: prueba materialización, calibración y constraints y
expone sus limitaciones de cola sin recortarlas.

El índice civil dejó de incorporar el hash completo de `baseline.yaml` en
`window_id`: la identidad pasó a depender solo de geometría y contenido
canónico. Dos builds dieron el mismo hash semántico `cc9ebedc…6389` y el mismo
SHA Parquet `4f45bab6…d13c`.

`utilities_value_added_share_gdp` no era constante: tenía 35 eventos train,
cinco valores distintos entre 1,5 y 1,9. El fallback cambió a
`nonzero_residual_mad` en vez de innovación cero.

## Auditoría downstream — Fase 11

### Complejidad y schema

Se eliminaron miembros sin consumidores (`iter_records`, copia `_groups`, una
fecha duplicada y una guarda dispersa). No aparecieron mixtures ni reporting de
Fase 12/13. El schema final quedó:

| Categoría | Canales | Dtype / escalado |
|---|---:|---|
| Valores model-ready | 28 | float32, escalados upstream |
| Observed masks | 28 | binario |
| Applicable masks | 25 | binario |
| Staleness | 25 | float32 |
| Release flags | 15 | binario |
| Filing flags | 10 | binario |
| Generated masks | 25 | binario |
| **Total** | **156** | |

El hash semántico fue
`713bcfb032beb8c65d97ffeb776a9815a0f67567909d5d9836fd5f362f152690`.
Se separó del SHA binario del JSON; el writer fijó LF para que el hash de bytes
fuese portable.

### Controles y candidatos

`train_mean` se ajustó únicamente con train. En validation obtuvo RMSE log
RV20 0,708254 y MAE de retorno 0,084961. Las métricas se calcularon por ticker
y después se promediaron equiponderando los 12.

### Ridge diagnostic evidence

Los 349 resúmenes dinámicos más 14 one-hot dieron 363 columnas, 41 constantes,
rango centrado 248, cero no finitos y máximo absoluto estandarizado 351,304 al
incluir validation. El solver float64 centró X/y, no regularizó el intercepto y
no reajustó scalers en validation.

| Alpha | Train MAE/RMSE/R² | Validation MAE/RMSE/R² | Pred val min/p50/p99/max | ‖coef‖ | Intercept | Condition |
|---:|---|---|---|---:|---:|---:|
| **Volatilidad** |||||||
| 0.01 | .041985/.062787/.511158 | 1.976498/14.568781/-10098.287 | 7.2e-8/.027111/.939049/1655.593 | 22.810 | -3.10e-8 | 1.695e8 |
| 0.1 | .042004/.062820/.510966 | 1.025620/5.927772/-1555.127 | 1.4e-7/.027653/.932344/648.718 | 9.231 | -1.37e-10 | 1.695e7 |
| 1 | .042044/.062864/.510523 | .410627/.748103/-9.210 | 9.6e-8/.035304/.995088/25.824 | 5.876 | 2.99e-11 | 1.695e6 |
| 10 | .042264/.063239/.505515 | .384699/.681867/-6.975 | 1.2e-7/.062298/1.144655/20.727 | 3.279 | 2.21e-12 | 1.695e5 |
| **Retorno** |||||||
| 0.01 | .040767/.052952/.262089 | .313775/.518219/-27.143 | -9.522/.062104/1.655327/2.324 | 54.710 | -5.79e-9 | 1.695e8 |
| 0.1 | .040825/.053039/.260864 | .276720/.448395/-20.062 | -9.119/.059856/1.645591/2.330 | 19.481 | -1.26e-9 | 1.695e7 |
| 1 | .040908/.053129/.259359 | .266437/.422716/-18.961 | -5.931/.047405/1.611618/2.219 | 8.739 | -8.91e-11 | 1.695e6 |
| 10 | .041104/.053325/.256363 | .262491/.405182/-18.899 | -1.776/.036097/1.506116/2.010 | 4.251 | -2.20e-12 | 1.695e5 |

Ridge mejoró train pero sufrió colinealidad y extrapolación temporal: los
resúmenes desplazados de validation amplificaron coeficientes inestables. Tests
lineales, de target constante, inversa y permutación descartaron fallos del
solver o de escala. La evidencia motivó no usar Ridge como utility probe.

### TCN diagnostic evidence

Las cifras son medias sobre las tres repeticiones certificadas por candidato.
Las TCN usaron padding causal, Huber, AdamW, dropout solo en train, early
stopping y restauración de 24/24 checkpoints; los grad norms inicial/final
fueron positivos en todas las corridas.

| Tarea/config | Loss train inicial→final | Best epoch medio | Best validation loss | Pred validation media±std | Rango |
|---|---|---:|---:|---|---|
| vol c16 lr3e-4 | 1.085→.253 | 3.00 | 1.268 | .288±.376 | .0248…7.979 |
| vol c16 lr1e-3 | .667→.225 | 2.67 | 1.117 | .632±1.673 | .0713…22.708 |
| vol c32 lr3e-4 | .968→.252 | 2.33 | 1.387 | 7.705±55.119 | .0238…1113.534 |
| vol c32 lr1e-3 | .759→.210 | 8.33 | 1.230 | .474±.815 | .0436…8.355 |
| ret c16 lr3e-4 | 1.219→.370 | 4.00 | 1.456 | -.031±.128 | -.775….393 |
| ret c16 lr1e-3 | .789→.369 | 1.67 | 1.244 | .009±.099 | -.453….451 |
| ret c32 lr3e-4 | 1.241→.368 | 3.67 | 1.176 | -.005±.080 | -.412….595 |
| ret c32 lr1e-3 | .825→.368 | 1.33 | 1.287 | -.028±.090 | -.476….462 |

Un fixture de 48 ventanas redujo Huber loss por debajo del 10 % de su valor
inicial y de 0,02; otro demostró causalidad exacta de representaciones pasadas.
La pérdida frente a controles fue empírica, no un defecto de implementación.

Roles finales:

- `train_mean`: candidate-grid winner de ambas tareas;
- `train_mean`: control incondicional de ambas tareas;
- `volatility_persistence`: control económico de volatilidad, RMSE log
  validation 0,453081;
- TCN c16/lr 0,001: utility probe de volatilidad;
- TCN c32/lr 0,0003: utility probe de retorno.

La permutación feature-specific demostró sensibilidad, no utilidad predictiva.
No se seleccionó ningún modelo usando datos sintéticos o test.

### Solapamiento, test y adapter

Las ventanas stride 1 comparten 59/60 sesiones (98,333 %), lo que reduce la
independencia efectiva. No hubo endpoints duplicados, cruces de split ni
endpoints embargados.

La lectura usa predicate pushdown antes de Pandas y un guard central en dataset,
scalers, fit, selección, evaluación y storage. Estado certificado:

```text
metadata_only_access=true
test_value_access=false
test_label_access=false
test_decision_influence=false
test_status=sealed_not_evaluated
```

El adapter productivo exige `causal_nowcast`, timestamps no futuros, schema de
25 features, `sample_id` y lineage. Conserva los tres retornos reales y labels;
bridge y colapso de muestras fallan.

### Cobertura y trazabilidad

| Ticker/feature | Eventos | Último period_end | Política |
|---|---:|---|---|
| CTRA/capex | 5 | 2016-12-31 | masks/staleness, sin imputación |
| D/capex | 41 | 2020-03-31 | masks/staleness, sin imputación |

Manifests registran commit, dirty state, package/implementation ID, hashes de
config/schema/input y code fingerprint. La clave fundamental se alineó con los
seis campos contractuales. La limpieza posterior retiró el extra scikit-learn
sin uso. Permanecen diferidos a limpieza/release los runs locales históricos,
el timestamp naive de bucketing, ADR 0002 Proposed y una segunda barrera de
manifest.

## Trazabilidad final

- PR #9: transforms, ventanas y benchmark.
- PR #10: constraints.
- PR #12: baseline simple.
- PR #13: downstream común.
- PR #16: contrato 2.0.1 y carry civil feature-specific.
- ADR 0005–0009 y los configs correspondientes son la autoridad actual.
