# Método simple compartido

`baseline_simple` combina un centro determinista con drift y ruido gaussiano
calibrados únicamente en eventos oficiales de train. Bridge interpola anchors;
causal usa solo el último anchor conocido. Los flujos se interpretan como
contribuciones o niveles diarios y se cierran exclusivamente en la capa común
de constraints cuando el aggregate está permitido.

Los cambios fundamentales se calculan primero dentro de cada ticker. Los
fallbacks sectoriales y globales combinan después esas innovaciones
intraempresa; nunca diferencian filings de compañías distintas entre sí. Una
feature sin dispersión real conserva innovación cero y emite warning.

## Auditoría de calibración previa a PR

La rejilla inicial terminaba en 2.0 y la NLL seguía descendiendo de forma
material. Se realizó una única ampliación autorizada a 2.5, 3.0 y 4.0. El mejor
candidato es 4.0 y continúa en el borde; por ello el manifest lo etiqueta como
`boundary_selected_after_single_expansion`, no como mínimo interior.

Para cada evento de validation se calcula la NLL gaussiana absoluta:

```text
predictive_scale = max(
    innovation_scale_daily * sqrt(horizon_calendar_days) * multiplier,
    1e-6,
)
predictive_variance = predictive_scale ** 2
NLL = 0.5 * (
    log(2*pi)
    + log(predictive_variance)
    + residual_model_ready**2 / predictive_variance
)
```

El residual está en espacio model-ready, después de la transformación semántica
y el escalado robusto ajustados solo con train. El multiplicador afecta tanto
al término logarítmico como al cuadrático. La escala diaria se propaga al
horizonte mediante `sqrt(horizon_calendar_days)` bajo la hipótesis explícita de
innovaciones diarias independientes. El suelo `1e-6` evita varianza nula. El
JSON de calibración conserva, para cada uno de los 2.269 eventos, identidad,
periodos, timestamps, horizonte, residual, escala diaria, escala antes y después
del multiplicador y contribución NLL. El desempate elige el multiplicador menor.

| Multiplicador | NLL total | Macro | Fundamentales | Stock endpoint | Flow sum | Flow average | Reference value |
|---:|---:|---:|---:|---:|---:|---:|---:|
| 0.25 | 14.152.599,825 | 7.035,502 | 14.145.564,323 | 14.095.068,751 | 50.683,340 | 464,937 | 6.382,798 |
| 0.50 | 3.538.147,442 | 1.757,711 | 3.536.389,730 | 3.523.765,872 | 12.670,202 | 115,924 | 1.595,444 |
| 0.75 | 1.572.508,389 | 780,462 | 1.571.727,926 | 1.566.117,330 | 5.630,821 | 51,317 | 708,921 |
| 1.00 | 884.534,866 | 438,487 | 884.096,378 | 880.940,413 | 3.167,085 | 28,717 | 398,650 |
| 1.25 | 566.101,497 | 280,241 | 565.821,256 | 563.801,428 | 2.026,757 | 18,265 | 255,047 |
| 1.50 | 393.125,406 | 194,306 | 392.931,101 | 391.528,429 | 1.407,339 | 12,593 | 177,045 |
| 2.00 | 221.132,242 | 108,905 | 221.023,337 | 220.234,308 | 791,475 | 6,963 | 99,495 |
| 2.50 | 141.524,067 | 69,415 | 141.454,651 | 140.949,646 | 506,447 | 4,365 | 63,609 |
| 3.00 | 98.280,181 | 47,990 | 98.232,190 | 97.881,465 | 351,637 | 2,959 | 44,120 |
| 4.00 | 55.282,105 | 26,733 | 55.255,372 | 55.058,042 | 197,741 | 1,571 | 24,751 |

Eventos por tipo: 1.136 `stock_endpoint`, 736 `flow_sum`, 205
`flow_average` y 192 `reference_value`. El descenso de 1.5 a 2.0 es 43,75 %;
no es una meseta ni un efecto de redondeo. Tras la ampliación, 4.0 sigue siendo
un óptimo de borde y se conserva con warning explícito.

### Diagnóstico de dominio de `stock_endpoint`

En el multiplicador 4.0, `stock_endpoint` aporta el 99,595 % de la suma NLL;
fundamentales aporta el 99,952 %. No es un efecto de magnitudes USD: todos los
residuos se evalúan después del transform y scaler train-only. La mediana de
`stock_endpoint` es -0,394, su p95 es 89,451 y su p99 es 809,029, frente a un
máximo de 60.531.242,630. La media queda dominada por una cola extrema, no por
el evento típico.

Las dos features principales son `long_term_debt` (90,933 % de la suma NLL) y
`equity` (8,646 %). Los máximos proceden de cambios oficiales concretos:
HAL pasa de deuda 10.316 a 1.500 millones USD entre 2019-Q4 y 2020-Q1 y vuelve
a 9.132 millones en 2020-Q4; OXY registra equity -172 millones en 2018-Q4 entre
valores cercanos a 21.000 millones. Son eventos únicos por periodo de la fuente
SEC certificada, no duplicados, repeticiones as-of ni restatements usados como
un día de horizonte. La NLL los expone como shocks fuera de la dispersión
robusta de train y no los recorta ni los oculta. Los percentiles completos por
dominio, constraint y cada feature quedan en `baseline_calibration.json`.

### Reproducibilidad del índice civil

El cambio binario `2dbf336d…4371` → `549b3a59…53df` se reconstruyó como un
cambio de lineage: el hash completo de `baseline.yaml` cambió cuando se amplió
la rejilla de ruido. Ese hash se almacenaba en las 2.040 filas y participaba en
`window_id`; no cambió la geometría de ninguna ventana. Ambos índices tenían
shape 2.040 × 11 e idénticos ticker, sector, split, fechas, lookback, stride,
input hash, orden y lineage, pero diferían en los 2.040 `config_hash` y
`window_id`.

El índice usa ahora un hash de configuración limitado a su semántica y un
`semantic_content_hash` portable calculado sobre columnas y filas canónicas,
sin metadatos Parquet ni lineage de ejecución. Dos construcciones consecutivas
produjeron contenido idéntico, SHA binario idéntico
`4f45bab6…d13c` y hash semántico idéntico `cc9ebedc…6389`. El SHA binario se
conserva como auditoría secundaria.

La auditoría también corrigió un falso positivo de constancia:
`utilities_value_added_share_gdp` tiene 35 eventos oficiales de train, cinco
valores exactos entre 1.5 y 1.9 y rango 0.4. La MAD de sus cambios redondeados
era cero, pero existían cambios no nulos. Ahora usa
`nonzero_residual_mad`, no innovación cero.

La entrada contiene 28 canales y la salida únicamente 25. Los tres retornos de
mercado son contexto causal. El índice civil usa 365 días y stride 28; el índice
XNYS de 252 sesiones se conserva sin cambios.

Comando:

```powershell
python -m synthfinance.cli build-simple-baseline
```

Los outputs completos son locales e ignorados. Bridge y causal se almacenan por
separado y toda muestra conserva `sample_id`, seed, ticker, split, modo y hashes.
