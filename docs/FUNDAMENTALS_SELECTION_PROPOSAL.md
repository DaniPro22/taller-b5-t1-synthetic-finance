# Selección fundamental aprobada

- Estado: **APPROVED AND FROZEN**
- Fecha: 2026-07-30
- Registry: `configs/data/fundamentals_pilot.yaml`, versión `1.0.0`
- Distribución: 6 Energy, 6 Utilities y 10 magnitudes
- Ranking original: exclusivamente train
- Gate posterior: existencia de eventos utilizables de cada empresa en train,
  validation y test; no modifica el score

## Empresas congeladas

| Sector | Ticker | CIK | Score train | Train/validation/test exportado |
|---|---|---|---:|---:|
| Energy | CVX | `0000093410` | 99,77 | 350 / 100 / 145 |
| Energy | DVN | `0001090012` | 98,80 | 318 / 104 / 158 |
| Energy | OXY | `0000797468` | 98,80 | 350 / 119 / 156 |
| Energy | CTRA | `0000858470` | 98,78 | 280 / 101 / 140 |
| Energy | OKE | `0001039684` | 98,22 | 322 / 111 / 156 |
| Energy | HAL | `0000045012` | 97,66 | 340 / 90 / 116 |
| Utilities | CNP | `0001130310` | 98,81 | 308 / 118 / 170 |
| Utilities | D | `0000715957` | 98,81 | 338 / 96 / 124 |
| Utilities | PEG | `0000788784` | 98,79 | 325 / 118 / 160 |
| Utilities | AEE | `0001002910` | 98,77 | 334 / 112 / 160 |
| Utilities | EIX | `0000827052` | 98,77 | 337 / 126 / 157 |
| Utilities | AEP | `0000004904` | 98,76 | 309 / 98 / 141 |

Correcciones humanas sobre la propuesta inicial:

- OKE y HAL sustituyen a NOV y HP, que carecían de eventos en test;
- AEP sustituye a PCG, que carecía de eventos en validation;
- validation y test se utilizaron únicamente como gate de viabilidad, no para
  recalcular el ranking ni evaluar resultados financieros futuros.

El resultado es un universo fijo de investigación. No representa de forma
históricamente completa los sectores y puede introducir sesgo de supervivencia.

## Magnitudes congeladas

| Feature | Columna fuente | Tipo | Unidad | Política |
|---|---|---|---|---|
| assets | `quarterly_assets_usd` | stock | USD | signo fuente |
| equity | `quarterly_equity_usd` | stock | USD | firmado |
| cash | `quarterly_cash_and_cash_equivalents_usd` | stock | USD | no negativo esperado |
| long_term_debt | `quarterly_long_term_debt_usd` | stock | USD | missing permitido y enmascarable |
| current_assets | `quarterly_current_assets_usd` | stock | USD | no negativo esperado |
| current_liabilities | `quarterly_current_liabilities_usd` | stock | USD | no negativo esperado |
| revenue | `quarterly_revenue_usd` | flujo trimestral | USD | signo fuente |
| net_income | `quarterly_net_income_usd` | flujo trimestral | USD | firmado |
| operating_cash_flow | `quarterly_operating_cash_flow_usd` | flujo trimestral | USD | firmado |
| capex | `quarterly_capital_expenditure_usd` | flujo trimestral | USD | conservar signo; nunca valor absoluto |

`quarterly_liabilities_usd` queda excluida por cobertura. Free cash flow no es
feature fuente: podrá derivarse posteriormente como OCF menos capex. No se
mezclan columnas quarterly con TTM, annual, YTD o ratios.

## Restatements

Se preservan todas las versiones. La clave lógica es:

```text
(ticker, cik, feature_id, period_end, available_at_ts, accession_number)
```

El exportador conserva `version_number`, `previous_value`,
`is_initial_publication`, `is_amendment`, `is_restatement`, accession, form,
concepto XBRL, `quarterly_feature_lineage_json`, `is_reliable` y
`availability_precision`.

Los flujos trimestrales normalizados pueden depender de dos accessions
—por ejemplo, para derivar un trimestre discreto desde acumulados—. En ese caso
`accession_number` conserva la combinación ordenada con `|`, sin descartar
ningún origen. Las 598 repeticiones idénticas de un estado PIT fueron
colapsadas por la clave completa y se declararon en quality; no se colapsó
ninguna versión diferente ni se deduplicó por `period_end`.

No existe todavía panel as-of ni frecuencia diaria.
