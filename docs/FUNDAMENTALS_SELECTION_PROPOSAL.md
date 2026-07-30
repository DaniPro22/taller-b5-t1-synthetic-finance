# Propuesta de selección fundamental

- Estado: **PROPOSAL — NOT FROZEN**
- Fecha: 2026-07-30
- Distribución: 6 Energy, 6 Utilities y 10 magnitudes
- Ranking: exclusivamente train
- Efecto operativo: ninguno; no exporta datasets

## 1. Empresas propuestas

### Energy

| Ticker | CIK | Score train | 10-Q / 10-K train | Cobertura media | Warning posterior |
|---|---|---:|---:|---:|---|
| CVX | 0000093410 | 99,77 | 30 / 9 | 100,0% | ninguno |
| DVN | 0001090012 | 98,80 | 29 / 9 | 98,9% | ninguno |
| OXY | 0000797468 | 98,80 | 29 / 9 | 98,9% | ninguno |
| CTRA | 0000858470 | 98,78 | 29 / 9 | 98,9% | ninguno |
| NOV | 0001021860 | 98,75 | 29 / 9 | 98,9% | sin eventos de test |
| HP | 0000046765 | 98,26 | 26 / 9 | 100,0% | 6 eventos validation; sin test |

Suplentes train-only:

1. OKE — 98,22;
2. HAL — 97,66;
3. RRC — 97,42, pero sin eventos validation/test;
4. MUR — 96,00, pero sin eventos validation/test.

### Utilities

| Ticker | CIK | Score train | 10-Q / 10-K train | Cobertura media | Warning posterior |
|---|---|---:|---:|---:|---|
| CNP | 0001130310 | 98,81 | 29 / 9 | 98,9% | ninguno |
| D | 0000715957 | 98,81 | 29 / 9 | 98,9% | ninguno |
| PCG | 0001004980 | 98,80 | 29 / 9 | 98,9% | sin eventos validation |
| PEG | 0000788784 | 98,79 | 29 / 9 | 98,9% | 1 restatement train |
| AEE | 0001002910 | 98,77 | 29 / 9 | 98,9% | ninguno |
| EIX | 0000827052 | 98,77 | 29 / 9 | 98,9% | ninguno |

Suplentes train-only:

1. AEP — 98,76;
2. DUK — 98,37;
3. EXC — 98,01;
4. PNW — 97,20.

## 2. Propuesta exacta de diez magnitudes

| # | Magnitud | Columna canónica | Tipo | Motivo | Riesgo |
|---:|---|---|---|---|---|
| 1 | assets | `quarterly_assets_usd` | stock | cobertura total y ancla contable | ninguno material |
| 2 | equity | `quarterly_equity_usd` | stock firmado | identidad contable y solvencia | dos restatements; dos conceptos XBRL |
| 3 | cash | `quarterly_cash_and_cash_equivalents_usd` | stock | liquidez | un ticker/CIK sin cobertura completa |
| 4 | long-term debt | `quarterly_long_term_debt_usd` | stock | apalancamiento | 75,2% de cobertura |
| 5 | current assets | `quarterly_current_assets_usd` | stock | liquidez operativa | ninguno material |
| 6 | current liabilities | `quarterly_current_liabilities_usd` | stock | liquidez operativa | cobertura casi completa |
| 7 | revenue | `quarterly_revenue_usd` | flujo trimestral | escala y actividad | conceptos XBRL compatibles múltiples |
| 8 | net income | `quarterly_net_income_usd` | flujo trimestral firmado | rentabilidad | cuatro restatements |
| 9 | operating cash flow | `quarterly_operating_cash_flow_usd` | flujo trimestral firmado | generación de caja | 96,8% de cobertura |
| 10 | capex | `quarterly_capital_expenditure_usd` | flujo trimestral | inversión y relevancia sectorial | conceptos múltiples; negativos auditados |

La propuesta sustituye liabilities total por capex. Liabilities obtiene el
peor score train (43,23), mientras capex alcanza 89,19 y aporta información
sectorial no redundante.

## 3. Matriz de cobertura train

Porcentajes de eventos train con valor disponible:

| Sector | Ticker | Assets | Equity | Cash | LT debt | Curr. assets | Curr. liab. | Revenue | Net income | OCF | Capex |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| Energy | CTRA | 100,0 | 100,0 | 100,0 | 100,0 | 100,0 | 100,0 | 97,4 | 97,4 | 97,4 | 97,4 |
| Energy | CVX | 100,0 | 100,0 | 100,0 | 100,0 | 100,0 | 100,0 | 100,0 | 100,0 | 100,0 | 100,0 |
| Energy | DVN | 100,0 | 100,0 | 100,0 | 100,0 | 100,0 | 100,0 | 97,4 | 97,4 | 97,4 | 97,4 |
| Energy | HP | 100,0 | 100,0 | 100,0 | 100,0 | 100,0 | 100,0 | 100,0 | 100,0 | 100,0 | 100,0 |
| Energy | NOV | 100,0 | 100,0 | 100,0 | 100,0 | 100,0 | 100,0 | 97,4 | 97,4 | 97,4 | 97,4 |
| Energy | OXY | 100,0 | 100,0 | 100,0 | 100,0 | 100,0 | 100,0 | 97,4 | 97,4 | 97,4 | 97,4 |
| Utilities | AEE | 100,0 | 100,0 | 100,0 | 100,0 | 100,0 | 100,0 | 97,4 | 97,4 | 97,4 | 97,4 |
| Utilities | CNP | 100,0 | 100,0 | 100,0 | 100,0 | 100,0 | 100,0 | 97,4 | 97,4 | 97,4 | 97,4 |
| Utilities | D | 100,0 | 100,0 | 100,0 | 100,0 | 100,0 | 100,0 | 97,4 | 97,4 | 97,4 | 97,4 |
| Utilities | EIX | 100,0 | 100,0 | 100,0 | 100,0 | 100,0 | 100,0 | 97,4 | 97,4 | 97,4 | 97,4 |
| Utilities | PCG | 100,0 | 100,0 | 100,0 | 100,0 | 100,0 | 100,0 | 97,4 | 97,4 | 97,4 | 97,4 |
| Utilities | PEG | 100,0 | 100,0 | 100,0 | 100,0 | 100,0 | 100,0 | 97,4 | 97,4 | 97,4 | 97,4 |

## 4. Suplentes por magnitud

| Orden | Magnitud | Score train | Uso posible | Limitación |
|---:|---|---:|---|---|
| 1 | free cash flow | 86,87 | recalcular después desde OCF y capex | derivada; no seleccionar independientemente |
| 2 | operating income | 76,15 | sustituir un flujo si se prioriza beneficio operativo | cobertura 74,4% |
| 3 | inventories | 73,66 | sustituir un stock para mayor foco Energy | cobertura desigual en Utilities |
| 4 | liabilities | 43,23 | identidad contable o derivación futura | cobertura insuficiente |

## 5. Restatements

La exportación futura, si se aprueba, no deberá colapsar versiones. Cada fila
conservará:

- clave lógica completa;
- `version_number`;
- `is_first_publication`;
- `is_amendment_component`;
- `is_restatement`;
- `previous_value`;
- accession del evento y accessions de lineage;
- concepto XBRL efectivo;
- flags de normalización.

## 6. Decisión humana requerida

El responsable debe aprobar, corregir o rechazar conjuntamente:

1. las seis empresas Energy;
2. las seis empresas Utilities;
3. las diez magnitudes;
4. la sustitución liabilities → capex;
5. los warnings de NOV, HP y PCG;
6. los suplentes y la política de restatements.

Hasta entonces no existe selección congelada, configuración productiva ni
dataset fundamental exportado.
