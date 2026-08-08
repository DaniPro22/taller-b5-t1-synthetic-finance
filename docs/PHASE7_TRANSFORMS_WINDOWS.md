# Fase 7 — Transformaciones y ventanas comunes

## Contrato congelado

La ADR 0005 congela una representación común ajustada exclusivamente con
`train`. El diccionario de columnas de Fase 6 sigue siendo la autoridad: solo
los roles `feature`, `mask`, `staleness` y `event_flag` pueden entrar en el
registro de inputs. Identificadores, labels, lineage, quality y niveles de
precios raw/adjusted quedan fuera.

El panel transformado conserva las 48.468 decisiones originales, incluidos los
720 targets inválidos. Los labels se copian sin transformar y se referencian
solo desde el índice downstream.

## Transformaciones exactas

| Familia | Transformación |
|---|---|
| Macro `count`, `stock`, `flow_sum`, `flow_average`, `index` no negativa | `log1p` |
| Macro `price`, `ratio` | identidad |
| Fundamentales assets, cash, long-term debt, current assets, current liabilities, revenue | `log1p` |
| Fundamentales equity, net income, operating cash flow, capex | `asinh` |
| Mercado propio, ETF sectorial y SPY | `log(adjClose[t] / adjClose[t-1])` dentro de cada split |

El retorno sectorial usa XLE para Energy y XLU para Utilities. No se vuelven a
sumar dividendos porque Tiingo `adjClose` ya es la serie total-return. El primer
retorno de cada ticker y split queda ausente, impidiendo una diferencia a través
de una frontera.

## Escalado e inversión

Para macro y mercado se ajusta un scaler por feature. Para fundamentales se
ajusta uno por ticker y feature:

```text
scaled = (transformed - median_train) / IQR_train
```

El estado persiste mediana, Q1, Q3, IQR, escala, fallback, observaciones train y
flag de constancia. Si IQR es cero se prueba `1.4826 × MAD`. Si ambos son cero
por la repetición diaria de un estado pero existen valores diferentes, se usa el
IQR de valores únicos. Solo una feature sin dispersión real usa escala 1 y
`constant_feature=true`. La inversión aplica primero la inversa robusta y después
`expm1`, `sinh` o identidad. Validation y test nunca participan en el fit.

El round-trip se audita sobre el `float32` realmente persistido, con atribución
de ticker, feature, split, fecha y fila. La tolerancia combinada es
`atol=1e-5 + rtol=5e-6 × |valor_original|`.

Missing observado se representa con valor escalado neutro 0 y
`observed_mask=0`. `applicable_mask=0` identifica variables del sector contrario
y no se interpreta como missing imputable. No hay forward-fill, interpolación,
imputación ni observaciones nuevas.

## Ventanas

Los índices almacenan metadata y posiciones, no tensores completos.

| Uso | Lookback | Stride | Target requerido | Total | Train | Validation | Test |
|---|---:|---:|---|---:|---:|---:|---:|
| Generativo | 252 | 20 | No | 1.968 | 1.212 | 300 | 456 |
| Downstream | 60 | 1 | Sí, válido | 45.144 | 26.220 | 7.896 | 11.028 |

Las primeras 20 sesiones de validation y test se excluyen por embargo. Ninguna
ventana cruza una partición, usa padding o materializa labels dentro de inputs.

## Outputs locales ignorados

```text
data/processed/transforms/panel_transform_state.json
data/processed/transforms/panel_transformed.parquet
data/processed/transforms/transform_quality.json
data/processed/transforms/transform_manifest.json
data/processed/windows/generative_window_index.parquet
data/processed/windows/downstream_window_index.parquet
data/processed/windows/window_quality.json
data/processed/windows/window_manifest.json
```

Construcción reproducible:

```powershell
python -m synthfinance.cli build-common-windows
```
