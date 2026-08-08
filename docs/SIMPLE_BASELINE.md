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

La NLL es la media por evento de `log(m) + 0.5 * (z/m)^2`, donde `z` es el
error causal del siguiente evento oficial normalizado con escala train-only y
`m` es el multiplicador. Las contribuciones de dominio y constraint son sumas
de términos divididas por los 2.269 eventos; por construcción suman la NLL
total. El desempate elige el multiplicador menor.

| Multiplicador | NLL total | Macro | Fundamentales | Stock endpoint | Flow sum | Flow average | Reference value |
|---:|---:|---:|---:|---:|---:|---:|---:|
| 0.25 | 14.152.602,716 | 7.036,856 | 14.145.565,860 | 14.095.070,273 | 50.684,035 | 465,309 | 6.383,099 |
| 0.50 | 3.538.150,332 | 1.759,065 | 3.536.391,268 | 3.523.767,395 | 12.670,896 | 116,296 | 1.595,745 |
| 0.75 | 1.572.511,279 | 781,815 | 1.571.729,464 | 1.566.118,852 | 5.631,516 | 51,689 | 709,222 |
| 1.00 | 884.537,756 | 439,841 | 884.097,916 | 880.941,935 | 3.167,780 | 29,090 | 398,951 |
| 1.25 | 566.104,387 | 281,594 | 565.822,793 | 563.802,950 | 2.027,452 | 18,638 | 255,348 |
| 1.50 | 393.128,297 | 195,659 | 392.932,638 | 391.529,952 | 1.408,034 | 12,965 | 177,346 |
| 2.00 | 221.135,132 | 110,258 | 221.024,874 | 220.235,831 | 792,170 | 7,335 | 99,796 |
| 2.50 | 141.526,957 | 70,769 | 141.456,189 | 140.951,168 | 507,142 | 4,737 | 63,910 |
| 3.00 | 98.283,072 | 49,344 | 98.233,728 | 97.882,987 | 352,332 | 3,331 | 44,421 |
| 4.00 | 55.284,996 | 28,086 | 55.256,910 | 55.059,565 | 198,436 | 1,943 | 25,052 |

Eventos por tipo: 1.136 `stock_endpoint`, 736 `flow_sum`, 205
`flow_average` y 192 `reference_value`. El descenso de 1.5 a 2.0 es 43,75 %;
no es una meseta ni un efecto de redondeo. Tras la ampliación, 4.0 sigue siendo
un óptimo de borde y se conserva con warning explícito.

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
