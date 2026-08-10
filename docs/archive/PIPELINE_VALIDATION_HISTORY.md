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

| Multiplicador | NLL total normalizada |
|---:|---:|
| 0,25 | 14.152.599,825 |
| 0,50 | 3.538.147,442 |
| 0,75 | 1.572.508,389 |
| 1,00 | 884.534,866 |
| 1,25 | 566.101,497 |
| 1,50 | 393.125,406 |
| 2,00 | 221.132,242 |
| 2,50 | 141.524,067 |
| 3,00 | 98.280,181 |
| 4,00 | 55.282,105 |

4,0 siguió siendo óptimo de borde y se etiquetó
`boundary_selected_after_single_expansion`, no mínimo interior. De 2.269
eventos de validation, 1.136 eran stock, 736 flow sum, 205 flow average y 192
reference value. Stock endpoint aportó 99,595 % de la suma NLL; deuda de HAL y
equity de OXY explicaron la cola extrema. Los eventos eran filings oficiales
únicos, no repeticiones as-of, y no se recortaron.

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

Ridge mejoraba train, pero se deterioraba out-of-time: 363 columnas, 41
constantes, rango estandarizado extremo y condición numérica alta. El mejor
alpha de la rejilla seguía muy por detrás de train_mean. Tests lineales,
constantes, de inversa y permutación descartaron un bug.

Las TCN usaron padding causal, Huber, AdamW, dropout solo en train, early
stopping y restauración de 24/24 checkpoints. Un fixture de 48 ventanas redujo
la loss por debajo del 10 % de su valor inicial; la pérdida frente a controles
fue empírica.

Roles finales:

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
seis campos contractuales. Hallazgos no bloqueantes quedaron diferidos a la
limpieza/release: extra scikit-learn sin uso, runs locales históricos, timestamp
naive de bucketing, ADR 0002 Proposed y una segunda barrera de manifest.

## Trazabilidad final

- PR #9: transforms, ventanas y benchmark.
- PR #10: constraints.
- PR #12: baseline simple.
- PR #13: downstream común.
- PR #16: contrato 2.0.1 y carry civil feature-specific.
- ADR 0005–0009 y los configs correspondientes son la autoridad actual.

