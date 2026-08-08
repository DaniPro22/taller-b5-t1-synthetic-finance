# Auditoría del registry de restricciones

## Resultado

La correspondencia es exhaustiva y sin sustituciones: 15/15 variables macro y
10/10 fundamentales. La validación compara los IDs, unidades y tipos con
`configs/data/macro_mvp.yaml`, `configs/data/fundamentals_pilot.yaml` y
`configs/data/panel_transforms.yaml`; una diferencia impide cargar el registry.

Todas las agregaciones se definen sobre `calendar_day`. Las tolerancias se
calculan como `abs_tol + rel_tol × max(1, |anchor|)` y reflejan la unidad y la
resolución declarada, no el rendimiento en validation o test.

## Mapping macro exacto

| Variable | Tipo | Constraint | Unidad | Bounds | abs_tol | rel_tol |
|---|---|---|---|---|---:|---:|
| initial_jobless_claims | count | flow_sum | number | ≥ 0 | 0.5 | 1e-10 |
| core_cpi | index | reference_value | index 1982–84=100 | ≥ 0 | 0.0005 | 1e-10 |
| industrial_production | index | reference_value | index 2017=100 | ≥ 0 | 0.0005 | 1e-10 |
| nonfarm_payrolls | count | reference_value | thousands of persons | ≥ 0 | 0.5 | 1e-10 |
| real_gdp | flow_average | flow_average | billion chained 2017 USD SAAR | ≥ 0 | 0.0005 | 1e-10 |
| commercial_crude_stocks_ex_spr_lease | stock | stock_endpoint | thousand barrels | ≥ 0 | 0.5 | 1e-10 |
| crude_field_production | flow_average | flow_average | thousand barrels/day | ≥ 0 | 0.5 | 1e-10 |
| working_natural_gas_storage | stock | stock_endpoint | Bcf | ≥ 0 | 0.5 | 1e-10 |
| dry_natural_gas_production | flow_sum | flow_sum | million cubic feet | ≥ 0 | 0.5 | 1e-10 |
| final_demand_energy_ppi | index | reference_value | index Nov-2009=100 | ≥ 0 | 0.0005 | 1e-10 |
| retail_electricity_sales | flow_sum | flow_sum | million kWh | ≥ 0 | 0.0005 | 1e-10 |
| average_retail_electricity_price | price | flow_average | cents/kWh | ≥ 0 | 0.0005 | 1e-10 |
| industrial_production_utilities | index | reference_value | index 2017=100 | ≥ 0 | 0.0005 | 1e-10 |
| utilities_value_added_share_gdp | ratio | reference_value | percent | [0, 100] | 0.0005 | 1e-10 |
| utility_scale_net_generation | flow_sum | flow_sum | thousand MWh | ≥ 0 | 0.0005 | 1e-10 |

`average_retail_electricity_price` es la única variable de tipo price con
promedio: el campo EIA es explícitamente average revenue per kWh. No se ha
generalizado `flow_average` a otros precios, índices o ratios.

## Mapping fundamental exacto

| Variable | Semántica | Constraint | Transform | Signo/bound | abs_tol | rel_tol |
|---|---|---|---|---|---:|---:|
| assets | stock | stock_endpoint | log1p | ≥ 0 | 0.5 USD | 1e-12 |
| equity | stock | stock_endpoint | asinh | signed | 0.5 USD | 1e-12 |
| cash | stock | stock_endpoint | log1p | ≥ 0 | 0.5 USD | 1e-12 |
| long_term_debt | stock | stock_endpoint | log1p | ≥ 0; missing permitido | 0.5 USD | 1e-12 |
| current_assets | stock | stock_endpoint | log1p | ≥ 0 | 0.5 USD | 1e-12 |
| current_liabilities | stock | stock_endpoint | log1p | ≥ 0 | 0.5 USD | 1e-12 |
| revenue | quarterly flow | flow_sum | log1p | ≥ 0 según contrato model-ready | 0.5 USD | 1e-12 |
| net_income | quarterly flow | flow_sum | asinh | signed | 0.5 USD | 1e-12 |
| operating_cash_flow | quarterly flow | flow_sum | asinh | signed | 0.5 USD | 1e-12 |
| capex | quarterly flow | flow_sum | asinh | source sign preserved | 0.5 USD | 1e-12 |

`current_liabilities` es la magnitud corriente aprobada; no equivale a total
liabilities. No se añade total liabilities ni free cash flow.

## Coherencia contable parcial

`implied_liabilities = assets - equity` solo se calcula si ambos valores están
observados y son aplicables. Un resultado negativo o extremo genera warning.
No se persiste como feature, no se genera obligatoriamente y nunca modifica
assets o equity. Por ello no existe una validación independiente de la identidad
contable completa.

## Conflictos auditados

- Cero variables sin mapping.
- Cero discrepancias de unidad o aggregation constraint.
- Cero relaciones contables no verificables añadidas.
- Cero tolerancias derivadas de validation/test.
- Cero uso del calendario bursátil para agregaciones.

