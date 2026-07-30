# Auditoría fundamental SEC — Fase 4.1

- Estado: `VALIDATED_READ_ONLY`
- Fecha: 2026-07-30
- Selección derivada: superada por la decisión humana documentada al final
- Fuente primaria: Parquet y JSON certificados
- Scoring: exclusivamente train, 2009-05-07–2018-12-31

## 1. Validación de la fuente

Las rutas se resolvieron exclusivamente mediante
`configs/data_sources/sec_fundamentals.yaml` y las variables SEC locales.
Las rutas explícitas coincidieron con las derivadas desde
`${SEC_FUNDAMENTALS_ROOT}`, `${SEC_SCOPE}` y `${SEC_PIT_SCOPE}`.

| Artefacto | Ruta contractual | Resultado |
|---|---|---|
| Raíz | `${SEC_FUNDAMENTALS_ROOT}` | configurada |
| Interfaz | `${SEC_FUNDAMENTALS_ROOT}/data/processed/${SEC_SCOPE}/model_interface/fundamental_features_event_pit.parquet` | 3.533 × 137; SHA-256 `ac3faf67ab971aab49c44c3251b7e044e62f86579b34af54e6db1d7bdcae1ee4` |
| Contrato | `${SEC_FUNDAMENTALS_ROOT}/data/processed/${SEC_SCOPE}/model_interface/model_feature_contract.json` | 95 features únicas y presentes |
| Universo elegible | `${SEC_FUNDAMENTALS_ROOT}/data/interim/${SEC_SCOPE}/universe/model_eligible_universe_pit.parquet` | 81 × 19 |
| Membresía PIT | `${SEC_FUNDAMENTALS_ROOT}/data/interim/${SEC_PIT_SCOPE}/universe/universe_membership_pit.parquet` | 145 × 30 |
| Quality gate | `${SEC_FUNDAMENTALS_ROOT}/data/processed/${SEC_SCOPE}/quality/model_interface_validation_report.json` | `ELIGIBLE_WITH_WARNINGS`; 0 errores |
| Certificación | `${SEC_FUNDAMENTALS_ROOT}/data/processed/${SEC_SCOPE}/quality/final_certification_report.json` | `CERTIFIED`; 0 bloqueos |

La interfaz contiene 70 tickers, 73 CIK y disponibilidad entre
2009-05-07T15:18:40Z y 2026-01-23T21:01:25Z. Tamaños, mtimes y hashes de los
seis artefactos fueron iguales antes y después de abrirlos.

No se abrió DuckDB, el agregado legado 3.181 × 24 ni ningún Parquet auxiliar.

## 2. Unidad de auditoría

La interfaz es un estado por evento con granularidad contractual:

```text
(ticker, cik, available_at_ts)
```

Para auditar magnitudes se expande únicamente
`quarterly_feature_lineage_json`. La clave lógica propuesta para preservar
versiones es:

```text
(ticker, cik, feature_id, period_end, available_at_ts, accession_number)
```

No se deduplica por `period_end`. La expansión produjo 43.614 eventos-feature,
cero duplicados de clave lógica:

- 39.195 primeras publicaciones;
- 4.419 versiones posteriores;
- 24 cambios de valor clasificados como restatements;
- 223 componentes marcados `amendment_component`;
- 32.950 eventos-feature de 10-Q y 10.664 de 10-K.

## 3. Mapping de las 14 candidatas

Todas las representaciones proceden de la capa `quarterly_*`. No se utilizan
TTM, ratios, columnas de edad ni valores raw YTD/annual.

| Concepto | Columna exacta | Tipo y periodo | Conceptos XBRL observados | Signo | Train eventos/pares | Restatements |
|---|---|---|---|---|---:|---:|
| assets | `quarterly_assets_usd` | stock instantáneo | `Assets` | ≥0 | 100,0% / 100,0% | 0 |
| liabilities | `quarterly_liabilities_usd` | stock instantáneo | `Liabilities` | ≥0 | 42,9% / 43,9% | 0 |
| equity | `quarterly_equity_usd` | stock instantáneo | `StockholdersEquity`; variante con NCI | firmado | 99,3% / 100,0% | 2 |
| cash | `quarterly_cash_and_cash_equivalents_usd` | stock instantáneo | `CashAndCashEquivalentsAtCarryingValue` | ≥0 | 98,5% / 98,5% | 0 |
| long-term debt | `quarterly_long_term_debt_usd` | stock instantáneo | `LongTermDebtNoncurrent` | ≥0 | 75,2% / 80,3% | 1 |
| current assets | `quarterly_current_assets_usd` | stock instantáneo | `AssetsCurrent` | ≥0 | 100,0% / 100,0% | 0 |
| current liabilities | `quarterly_current_liabilities_usd` | stock instantáneo | `LiabilitiesCurrent` | ≥0 | 99,9% / 100,0% | 0 |
| revenue | `quarterly_revenue_usd` | flujo trimestral discreto normalizado | `Revenues`; `SalesRevenueNet`; contract revenue | firmado, normalmente ≥0 | 85,6% / 93,9% | 5 |
| net income | `quarterly_net_income_usd` | flujo trimestral discreto normalizado | `NetIncomeLoss`; `ProfitLoss` | firmado | 97,1% / 100,0% | 4 |
| operating cash flow | `quarterly_operating_cash_flow_usd` | flujo trimestral discreto normalizado | `NetCashProvidedByUsedInOperatingActivities` | firmado | 96,8% / 98,5% | 0 |
| capex | `quarterly_capital_expenditure_usd` | flujo trimestral discreto normalizado | PP&E; productive assets; oil & gas property | normalmente ≥0; conservar negativos | 87,8% / 92,4% | 1 |
| free cash flow | `quarterly_free_cash_flow_usd` | flujo trimestral discreto derivado | OCF menos conceptos capex | firmado | 85,8% / 89,4% | 7 |
| operating income | `quarterly_operating_income_usd` | flujo trimestral discreto normalizado | `OperatingIncomeLoss` | firmado | 74,4% / 80,3% | 4 |
| inventories | `quarterly_inventory_usd` | stock instantáneo | `InventoryNet` | ≥0 | 73,4% / 74,2% | 0 |

“Trimestral discreto normalizado” significa que el producto certificado ya
reconcilió componentes YTD o annual para obtener el trimestre. El auditor no
mezcla ni reconstruye esas capas.

La interfaz no publica un booleano `is_reliable` por celda. El porcentaje de
fiabilidad se define conservadoramente como celda presente en la interfaz
certificada y sin flags `unreliable`, `invalid`, `conflict` o `ambiguous`.
`mixed_xbrl_concepts` y `amendment_component` se conservan como warnings, no se
ocultan. Bajo esta definición las celdas auditadas son 100% certificadas.

## 4. Método de ranking train-only

El score de magnitud usa exclusivamente:

```text
100 × (0,70 × cobertura de eventos train
     + 0,30 × cobertura de ticker/CIK train)
```

El score de empresa usa únicamente train y las diez magnitudes propuestas:

```text
100 × (
  0,55 × cobertura media de features
  + 0,15 × cobertura temporal
  + 0,15 × densidad trimestral de filings
  + 0,10 × fiabilidad certificada
  + 0,05 × presencia de 10-Q y 10-K
)
```

La elegibilidad exige identidad ticker/CIK continua y membresía que solape
train. Validation y test no intervienen en ningún componente del score.

## 5. Ranking train-only

### Energy

| Rank | Ticker | CIK | Score | Eventos train | Cobertura 10 | Val eventos | Test eventos |
|---:|---|---|---:|---:|---:|---:|---:|
| 1 | CVX | 0000093410 | 99,77 | 39 | 100,0% | 12 | 17 |
| 2 | DVN | 0001090012 | 98,80 | 38 | 98,9% | 12 | 16 |
| 3 | OXY | 0000797468 | 98,80 | 38 | 98,9% | 12 | 17 |
| 4 | CTRA | 0000858470 | 98,78 | 38 | 98,9% | 12 | 16 |
| 5 | NOV | 0001021860 | 98,75 | 38 | 98,9% | 11 | 0 |
| 6 | HP | 0000046765 | 98,26 | 35 | 100,0% | 6 | 0 |
| 7 | OKE | 0001039684 | 98,22 | 36 | 100,0% | 12 | 16 |
| 8 | HAL | 0000045012 | 97,66 | 37 | 97,6% | 12 | 16 |
| 9 | RRC | 0000315852 | 97,42 | 37 | 97,8% | 0 | 0 |
| 10 | MUR | 0000717423 | 96,00 | 32 | 98,1% | 0 | 0 |
| 11 | SLB | 0000087347 | 95,59 | 38 | 93,2% | 12 | 17 |
| 12 | MPC | 0001510295 | 95,52 | 30 | 98,7% | 12 | 16 |

### Utilities

| Rank | Ticker | CIK | Score | Eventos train | Cobertura 10 | Val eventos | Test eventos |
|---:|---|---|---:|---:|---:|---:|---:|
| 1 | CNP | 0001130310 | 98,81 | 38 | 98,9% | 12 | 17 |
| 2 | D | 0000715957 | 98,81 | 38 | 98,9% | 12 | 16 |
| 3 | PCG | 0001004980 | 98,80 | 38 | 98,9% | 0 | 13 |
| 4 | PEG | 0000788784 | 98,79 | 38 | 98,9% | 12 | 16 |
| 5 | AEE | 0001002910 | 98,77 | 38 | 98,9% | 12 | 16 |
| 6 | EIX | 0000827052 | 98,77 | 38 | 98,9% | 13 | 16 |
| 7 | AEP | 0000004904 | 98,76 | 38 | 98,9% | 12 | 16 |
| 8 | DUK | 0001326160 | 98,37 | 37 | 98,9% | 12 | 16 |
| 9 | EXC | 0001109357 | 98,01 | 36 | 98,9% | 12 | 16 |
| 10 | PNW | 0000764622 | 97,20 | 34 | 98,8% | 12 | 16 |
| 11 | CMS | 0000811156 | 97,17 | 34 | 98,8% | 12 | 16 |
| 12 | PPL | 0000922224 | 97,16 | 39 | 96,7% | 12 | 16 |

Los conteos de validation/test son diagnósticos posteriores. NOV y HP no tienen
eventos en test; PCG no tiene eventos en validation. No se alteró el ranking
para corregir esos warnings.

## 6. Restatements y versiones

- Primera publicación: primera combinación temporal de
  `(ticker, CIK, feature, period_end)`.
- Versión posterior: cualquier evento posterior con distinta disponibilidad o
  accession.
- Amendment: formulario `/A` cuando exista o lineage con
  `amendment_component`.
- Restatement: versión posterior cuyo valor difiere del valor conocido en la
  versión previa.
- Múltiples filings: permanecen como filas separadas aunque compartan
  `period_end`.

El futuro exportador deberá conservar `version_number`,
`is_first_publication`, `is_amendment_component`, `is_restatement` y
`previous_value`. El panel as-of no se construye en esta subfase.

## 7. Riesgos

- La cobertura de liabilities total es solo 42,9% en train.
- Long-term debt tiene 75,2% de cobertura y requiere missing mask.
- Revenue y capex usan más de un concepto XBRL compatible; el lineage debe
  conservar el concepto efectivo.
- Capex contiene 36 importes negativos en la historia completa; no deben
  corregirse silenciosamente.
- Equity, revenue, net income, capex y operating income presentan cambios de
  valor posteriores.
- NOV y HP no cubren test; PCG no cubre validation.
- La propuesta es un universo de investigación fijo, no una cartera
  históricamente representativa del sector.

## 8. Decisión humana posterior

La auditoría y el ranking train-only permanecen como evidencia histórica. El
responsable aplicó después un gate de viabilidad empresarial por splits, sin
recalcular el score:

- OKE y HAL sustituyen a NOV y HP por ausencia de eventos de estas últimas en
  test;
- AEP sustituye a PCG por ausencia de eventos de esta última en validation.

La selección definitiva se congela en
`configs/data/fundamentals_pilot.yaml`. Los resultados del exportador se
documentan en `docs/FUNDAMENTALS_PILOT.md`.
