# Inventario de descubrimiento

Fecha de inspección: 2026-07-29

Fase: 0 — corrección exclusiva del descubrimiento SEC

Estado: completo para revisión; no autoriza la Fase 1

## 1. Alcance y reglas de esta corrección

La verificación se repitió aplicando literalmente la sección 7.0 de
`AGENTS.md` y `docs/CODEX_SEC_DATA_HANDOFF.md`.

- No se buscaron candidatos SEC por nombre ni se eligió el primer Parquet
  encontrado.
- No se consultó DuckDB.
- No se copiaron datos al repositorio del taller.
- No se creó `.env`.
- No se creó `src/`, scaffold, configuración adicional ni rama de Fase 1.
- Todos los Parquet y JSON externos se abrieron en modo de solo lectura.

La raíz y los scopes usados fueron exactamente:

```text
SEC_FUNDAMENTALS_ROOT=C:/Users/dgall/Desktop/TFM_LOCAL/NUEVA TFM/DATA_FUNDAMENTAL_EXTRACTOR
SEC_SCOPE=energy_utilities_sec_fmp_validation_2000_2026
SEC_PIT_SCOPE=sp500_energy_utilities_pit_2000
```

El documento solicitado como
`configs/data_sources/sec_fundamentals.yaml` no existe en el checkout. Se leyó
el archivo disponible:

```text
configs/data_sources/sec_fundamentals_contract.yaml
```

Este último declara `access_mode: read_only` y contiene las mismas rutas,
scopes y expectativas de la sección 7.0. No se renombró ni se creó ningún
archivo de configuración.

## 2. Materiales docentes locales

Los siguientes archivos permanecen fuera del repositorio:

| Archivo | Bytes | SHA-256 |
|---|---:|---|
| `2026_Taller_Generativos.pdf` | 1.123.979 | `969AA4F7845148FDF8943FAADA163DA6229B28070D7EF96986284F53EF8478A7` |
| `Taller_B5_T1.pdf` | 53.910 | `69B2CB44DB19DCCF5D2895017E3734E014359EFB6D37BB6D6AB6901CD5B30977` |
| `Taller_con_Datos_SP500_promedio.ipynb` | 2.149.282 | `CDE64641F62649FB8821FA6E0A578B3609B1F94E623DC3BE2390C8AF7A1A4EE4` |
| `Taller_GANs.ipynb` | 1.233.034 | `78E6B09BA427C35C8DC6766AB07FA5051F2F0047EF4446582D139EA631D0A0C5` |
| `Taller_Gaussian_solution.ipynb` | 925.703 | `AA20228AD94B45523494479397B9671ABF1FECFDE727CCD2D6DD4B97701F3D60` |

No se subirán materiales del profesor sin autorización y licencia explícitas.

## 3. Entorno técnico de la verificación

| Componente | Estado |
|---|---|
| Sistema operativo | Windows |
| Git | 2.53.0.windows.1 |
| GitHub CLI | 2.95.0 |
| Sesión GitHub | `DaniPro22` |
| Python usado para la auditoría SEC | 3.14.3 |
| PyArrow usado | 23.0.1 |
| Python exigido para el proyecto | 3.11 |
| Python 3.11 local | 3.11.9, sin PyArrow instalado |
| Modo de acceso SEC | read-only |
| Protección del repositorio privado | no disponible con el plan actual (HTTP 403) |

El uso de Python 3.14 se limita a esta inspección read-only porque era el
intérprete local con PyArrow disponible. La Fase 1, cuando sea autorizada,
deberá crear un entorno reproducible con Python 3.11.

## 4. Artefactos obligatorios: rutas realmente abiertas

Los seis artefactos obligatorios existen:

| Artefacto | Ruta absoluta abierta | Bytes | SHA-256 |
|---|---|---:|---|
| Interfaz model-ready | `C:/Users/dgall/Desktop/TFM_LOCAL/NUEVA TFM/DATA_FUNDAMENTAL_EXTRACTOR/data/processed/energy_utilities_sec_fmp_validation_2000_2026/model_interface/fundamental_features_event_pit.parquet` | 6.291.155 | `AC3FAF67AB971AAB49C44C3251B7E044E62F86579B34AF54E6DB1D7BDCAE1EE4` |
| Contrato de features | `C:/Users/dgall/Desktop/TFM_LOCAL/NUEVA TFM/DATA_FUNDAMENTAL_EXTRACTOR/data/processed/energy_utilities_sec_fmp_validation_2000_2026/model_interface/model_feature_contract.json` | 10.180 | `DC3F112EA440F4F2CECA27D9E7A41836FFA6253BDB0DCCCF26C83DFAAD980CE6` |
| Universo elegible | `C:/Users/dgall/Desktop/TFM_LOCAL/NUEVA TFM/DATA_FUNDAMENTAL_EXTRACTOR/data/interim/energy_utilities_sec_fmp_validation_2000_2026/universe/model_eligible_universe_pit.parquet` | 16.515 | `2C71AA7E55BB85A9E3713FE96C1BE40A24BE8C1A0C7BF4A8FC25E9D0A020EFE6` |
| Membresía histórica PIT | `C:/Users/dgall/Desktop/TFM_LOCAL/NUEVA TFM/DATA_FUNDAMENTAL_EXTRACTOR/data/interim/sp500_energy_utilities_pit_2000/universe/universe_membership_pit.parquet` | 39.008 | `D1E0608B88F77216116DEE51F01AB4FC8BF62CD762C29230D20E4F86C7D3366E` |
| Quality gate model-ready | `C:/Users/dgall/Desktop/TFM_LOCAL/NUEVA TFM/DATA_FUNDAMENTAL_EXTRACTOR/data/processed/energy_utilities_sec_fmp_validation_2000_2026/quality/model_interface_validation_report.json` | 1.796 | `808430DC2887928A3E748EE9609EFC43ADF40173E1D7FDD076B05ECE19AA2510` |
| Certificación final | `C:/Users/dgall/Desktop/TFM_LOCAL/NUEVA TFM/DATA_FUNDAMENTAL_EXTRACTOR/data/processed/energy_utilities_sec_fmp_validation_2000_2026/quality/final_certification_report.json` | 42.571 | `63531D66FE40A27C76791E09D42C62D1898578B21F7E6E7106BE93F4F25F7A61` |

Resultado: **6/6 artefactos obligatorios presentes**.

## 5. Interfaz fundamental certificada

### 5.1 Shape y granularidad

El metadata Parquet confirma:

```text
rows=3533
columns=137
```

El contrato JSON declara:

```text
interface=fundamental_features_event_pit.parquet
schema_version=1
granularity=[ticker, cik, available_at_ts]
```

### 5.2 Cobertura temporal y entidades

| Métrica | Evidencia |
|---|---|
| `available_at_ts` mínimo | `2009-05-07T15:18:40+00:00` |
| `available_at_ts` máximo | `2026-01-23T21:01:25+00:00` |
| `period_end` mínimo | `2009-03-31` |
| `period_end` máximo | `2025-12-31` |
| Tickers efectivos | 70 |
| CIK efectivos | 73 |
| Eventos Energy | 1.838 |
| Eventos Utilities | 1.695 |

Tickers efectivos:

```text
AEE, AEP, AES, APA, ATO, AWK, BKR, CEG, CMS, CNP, CNX, COP, CTRA, CVX,
CXO, D, DTE, DUK, DVN, EIX, EOG, EQT, ES, ETR, EVRG, EXC, EXE, FANG,
FE, FTI, HAL, HES, HP, KMI, LNT, MPC, MRO, MUR, NBL, NBR, NEE, NI, NOV,
NRG, OKE, OXY, PCG, PEG, PNW, PPL, PSX, PXD, QEP, RIG, RRC, SE, SLB, SO,
SRE, SUN, TPL, TRGP, VLO, VST, WEC, WMB, WPX, XEC, XEL, XOM
```

CIK efectivos:

```text
0000004447, 0000004904, 0000006769, 0000033213, 0000034088,
0000045012, 0000046765, 0000065984, 0000072207, 0000072741,
0000072903, 0000087347, 0000092122, 0000093410, 0000095304,
0000101778, 0000107263, 0000315852, 0000352541, 0000715957,
0000717423, 0000731802, 0000753308, 0000764622, 0000783325,
0000788784, 0000797468, 0000808362, 0000811156, 0000821189,
0000827052, 0000858470, 0000874761, 0000895126, 0000922224,
0000936340, 0001002910, 0001004980, 0001013871, 0001021860,
0001031296, 0001032208, 0001035002, 0001038357, 0001039684,
0001070412, 0001090012, 0001108827, 0001109357, 0001111711,
0001130310, 0001135152, 0001163165, 0001163739, 0001168054,
0001326160, 0001358071, 0001373835, 0001389170, 0001410636,
0001451505, 0001506307, 0001510295, 0001518832, 0001534701,
0001539838, 0001681459, 0001692819, 0001701605, 0001711269,
0001811074, 0001841666, 0001868275
```

La diferencia entre 70 tickers y 73 CIK es una característica observada de la
interfaz PIT; no se deduplicó ni corrigió durante el descubrimiento.

### 5.3 Schema Arrow completo

Todos los campos son nullable en el Parquet:

```text
ticker: large_string
cik: large_string
entity_name: large_string
gics_sector: large_string
available_at: timestamp[ns]
available_at_ts: timestamp[ns, tz=UTC]
availability_precision: large_string
event_sequence: int64
event_has_quarterly_update: bool
event_has_ttm_update: bool
event_has_ratio_update: bool
period_end: timestamp[us]
latest_quarterly_period_end: timestamp[us]
latest_ttm_period_end: timestamp[us]
latest_ratio_period_end: timestamp[us]
days_since_period_end: double
fundamental_filing_accession_number: string
fundamental_filing_form_type: string
fundamental_filing_available_at_ts: timestamp[us, tz=UTC]
previous_fundamental_filing_available_at_ts: timestamp[us, tz=UTC]
days_since_current_fundamental_filing: double
days_since_previous_fundamental_filing: double
membership_valid_from: timestamp[ns]
membership_valid_to: timestamp[ns]
membership_ticker: large_string
membership_match_method: large_string
membership_source: large_string
membership_source_sha256: large_string
membership_source_snapshot_date: timestamp[ns]
quarterly_assets_usd: double
quarterly_capital_expenditure_usd: double
quarterly_cash_and_cash_equivalents_usd: double
quarterly_current_assets_usd: double
quarterly_current_liabilities_usd: double
quarterly_equity_usd: double
quarterly_free_cash_flow_usd: double
quarterly_inventory_usd: double
quarterly_liabilities_usd: double
quarterly_long_term_debt_usd: double
quarterly_net_income_usd: double
quarterly_operating_cash_flow_usd: double
quarterly_operating_income_usd: double
quarterly_revenue_usd: double
quarterly_working_capital_usd: double
quarterly_assets_usd_age_days: double
quarterly_capital_expenditure_usd_age_days: double
quarterly_cash_and_cash_equivalents_usd_age_days: double
quarterly_current_assets_usd_age_days: double
quarterly_current_liabilities_usd_age_days: double
quarterly_equity_usd_age_days: double
quarterly_free_cash_flow_usd_age_days: double
quarterly_inventory_usd_age_days: double
quarterly_liabilities_usd_age_days: double
quarterly_long_term_debt_usd_age_days: double
quarterly_net_income_usd_age_days: double
quarterly_operating_cash_flow_usd_age_days: double
quarterly_operating_income_usd_age_days: double
quarterly_revenue_usd_age_days: double
quarterly_working_capital_usd_age_days: double
ttm_revenue_usd: double
ttm_net_income_usd: double
ttm_operating_income_usd: double
ttm_operating_cash_flow_usd: double
ttm_free_cash_flow_usd: double
ttm_capital_expenditure_usd: double
ttm_revenue_usd_age_days: double
ttm_net_income_usd_age_days: double
ttm_operating_income_usd_age_days: double
ttm_operating_cash_flow_usd_age_days: double
ttm_free_cash_flow_usd_age_days: double
ttm_capital_expenditure_usd_age_days: double
ttm_net_margin: double
ttm_operating_margin: double
ttm_roa: double
ttm_roe: double
ttm_asset_turnover: double
ttm_fcf_margin: double
ttm_ocf_margin: double
capex_to_revenue: double
current_ratio: double
cash_ratio: double
working_capital_to_assets: double
debt_to_assets: double
debt_to_equity: double
quarterly_revenue_yoy_growth: double
quarterly_net_income_yoy_growth: double
quarterly_operating_income_yoy_growth: double
quarterly_operating_cash_flow_yoy_growth: double
quarterly_free_cash_flow_yoy_growth: double
quarterly_capital_expenditure_yoy_growth: double
ttm_revenue_yoy_growth: double
ttm_net_income_yoy_growth: double
ttm_operating_income_yoy_growth: double
ttm_operating_cash_flow_yoy_growth: double
ttm_free_cash_flow_yoy_growth: double
ttm_capital_expenditure_yoy_growth: double
ttm_net_margin_age_days: double
ttm_operating_margin_age_days: double
ttm_roa_age_days: double
ttm_roe_age_days: double
ttm_asset_turnover_age_days: double
ttm_fcf_margin_age_days: double
ttm_ocf_margin_age_days: double
capex_to_revenue_age_days: double
current_ratio_age_days: double
cash_ratio_age_days: double
working_capital_to_assets_age_days: double
debt_to_assets_age_days: double
debt_to_equity_age_days: double
quarterly_revenue_yoy_growth_age_days: double
quarterly_net_income_yoy_growth_age_days: double
quarterly_operating_income_yoy_growth_age_days: double
quarterly_operating_cash_flow_yoy_growth_age_days: double
quarterly_free_cash_flow_yoy_growth_age_days: double
quarterly_capital_expenditure_yoy_growth_age_days: double
ttm_revenue_yoy_growth_age_days: double
ttm_net_income_yoy_growth_age_days: double
ttm_operating_income_yoy_growth_age_days: double
ttm_operating_cash_flow_yoy_growth_age_days: double
ttm_free_cash_flow_yoy_growth_age_days: double
ttm_capital_expenditure_yoy_growth_age_days: double
quarterly_source_accns: large_string
quarterly_source_concepts: large_string
quarterly_normalization_flags: large_string
quarterly_feature_lineage_json: large_string
ttm_source_accns: large_string
ttm_source_concepts: large_string
ttm_normalization_flags: large_string
ttm_feature_lineage_json: large_string
ratio_source_accns: string
ratio_source_concepts: string
ratio_warning_flags: string
ratio_component_lineage_json: string
n_quarterly_features_available: int64
n_ttm_features_available: int64
n_ratio_features_available: int64
model_interface_flags: large_string
```

## 6. Contrato de 95 features

`model_feature_contract.json` contiene una lista
`trainable_feature_columns` con:

```text
count=95
unique_count=95
missing_from_interface_schema=[]
```

La allowlist incluye exclusivamente los 95 campos autorizados; no fue inferida
por patrones de nombres. Se distribuye así:

- 3 campos de staleness general;
- 15 magnitudes trimestrales;
- 15 edades trimestrales;
- 6 magnitudes TTM;
- 6 edades TTM;
- 25 ratios/crecimientos;
- 25 edades de ratios/crecimientos.

El contrato prohíbe entrenar directamente con:

```text
membership_valid_to
membership_source_snapshot_date
membership_source_sha256
fundamental_filing_accession_number
quarterly_feature_lineage_json
ttm_feature_lineage_json
ratio_component_lineage_json
```

## 7. Universos PIT

### 7.1 Universo elegible

`model_eligible_universe_pit.parquet` existe y presenta:

| Métrica | Valor |
|---|---:|
| Shape | 81 × 19 |
| Filas elegibles (`is_model_eligible=true`) | 81 |
| Tickers | 71 |
| CIK | 76 |
| Filas Energy | 48 |
| Filas Utilities | 33 |
| `valid_from` | 2000-01-03 a 2025-03-24 |
| `valid_to` | 2001-08-29 a 2026-01-30 |

### 7.2 Membresía histórica

`universe_membership_pit.parquet` existe exactamente dentro de
`sp500_energy_utilities_pit_2000`:

| Métrica | Valor |
|---|---:|
| Shape | 145 × 30 |
| Intervalos con `is_member=true` | 145 |
| Tickers históricos | 133 |
| CIK | 136 |
| Intervalos Energy | 85 |
| Intervalos Utilities | 60 |
| `valid_from` | 2000-01-03 a 2025-03-24 |
| `valid_to` | 2000-01-28 a 2025-07-17 |

## 8. Quality gates

### 8.1 Model interface validation

El JSON devuelve:

```text
status=PASS_WITH_WARNINGS
model_readiness=ELIGIBLE_WITH_WARNINGS
n_errors=0
n_warnings=19
n_events=3533
n_tickers=70
n_ciks=73
overall_feature_coverage=0.6989256574656346
```

La condición exigida es correcta: `model_readiness` es
`ELIGIBLE_WITH_WARNINGS` y hay cero errores. Se conserva también el valor del
campo general `status` para evitar confundir ambos.

### 8.2 Final certification

El JSON devuelve:

```text
status=CERTIFIED
blocking_failures=[]
scope=energy_utilities_sec_fmp_validation_2000_2026
membership_scope=sp500_energy_utilities_pit_2000
```

## 9. Tablas auxiliares autorizadas

También se abrieron por sus rutas literales:

| Artefacto | Ruta absoluta abierta | Shape | SHA-256 |
|---|---|---:|---|
| `fundamentals_quarterly_pit.parquet` | `C:/Users/dgall/Desktop/TFM_LOCAL/NUEVA TFM/DATA_FUNDAMENTAL_EXTRACTOR/data/processed/energy_utilities_sec_fmp_validation_2000_2026/fundamentals_normalized/fundamentals_quarterly_pit.parquet` | 75.408 × 39 | `0653C67D9003F8873CA18C034A6A39FB81231D19D5C2B9F0C4D157087B5D43D4` |
| `fundamentals_ttm_pit.parquet` | `C:/Users/dgall/Desktop/TFM_LOCAL/NUEVA TFM/DATA_FUNDAMENTAL_EXTRACTOR/data/processed/energy_utilities_sec_fmp_validation_2000_2026/fundamentals_normalized/fundamentals_ttm_pit.parquet` | 50.819 × 22 | `78BF801F1168029018435186ADA455B7E290557A4DB444819FA52E8EB5AFF773` |
| `fundamental_ratios_pit.parquet` | `C:/Users/dgall/Desktop/TFM_LOCAL/NUEVA TFM/DATA_FUNDAMENTAL_EXTRACTOR/data/processed/energy_utilities_sec_fmp_validation_2000_2026/fundamentals_normalized/fundamental_ratios_pit.parquet` | 17.666 × 61 | `1D2B03652C6FFD79C2AC8CBE5598D974DADBAF2B249EAAF396CFC9E869BCFE48` |
| `fundamental_restatements.parquet` | `C:/Users/dgall/Desktop/TFM_LOCAL/NUEVA TFM/DATA_FUNDAMENTAL_EXTRACTOR/data/processed/energy_utilities_sec_fmp_validation_2000_2026/fundamentals_normalized/fundamental_restatements.parquet` | 31.640 × 26 | `DEC26181340ED7AF65BB9E4DFD17D41274E0ADC43728319A02E583572AA9C7CE` |
| `features_fundamental_by_filing.parquet` | `C:/Users/dgall/Desktop/TFM_LOCAL/NUEVA TFM/DATA_FUNDAMENTAL_EXTRACTOR/data/processed/energy_utilities_sec_fmp_validation_2000_2026/features/features_fundamental_by_filing.parquet` | 4.324 × 35 | `4EEDA5680FBFF2F0444EE041337A898FEF140348B9F0C8FD5062ECA9683E0319` |

No se abrieron como inputs predictivos las tablas de `source_validation`.

## 10. Clasificación del archivo 3.181 × 24

La ruta exacta previamente abierta fue:

```text
C:/Users/dgall/Desktop/Master_MIAX_14/TFM/data/processed/features/features_fundamental_by_filing.parquet
```

Evidencia:

| Propiedad | Valor |
|---|---|
| Shape | 3.181 × 24 |
| SHA-256 | `44ADB78C2AA17B21315705F9F8567BEE86F238A0E1A0F0F910B2D451598716DD` |
| Tickers / CIK | 52 / 52 |
| Formularios | 798 `10-K`; 2.383 `10-Q` |
| `available_at` | 2009-05-07 a 2026-05-11 |
| `period_end` | 2009-03-31 a 2026-03-31 |
| Tiene `available_at_ts` UTC | no |
| Tiene `event_sequence` | no |
| Está bajo `SEC_FUNDAMENTALS_ROOT` certificado | no |

Era un artefacto legado de otro proyecto y otra raíz: una tabla agregada por
filing `10-K`/`10-Q`. No era una muestra de la interfaz certificada, no era
`model-ready`, no estaba respaldada por la allowlist de 95 features y no debía
haberse descrito como “Parquet principal”. Se conserva únicamente como
evidencia de la detección anterior y queda excluida de la futura integración.

Existe además otro `features_fundamental_by_filing.parquet` autorizado en el
scope certificado, con 4.324 × 35. Tampoco sustituye la interfaz model-ready:
es una tabla auxiliar explícitamente separada.

## 11. Política sobre DuckDB

No se abrió ni consultó ningún DuckDB durante esta repetición. La fuente
primaria queda fijada en:

1. Parquet model-ready;
2. contrato JSON;
3. universos Parquet;
4. quality gates JSON.

DuckDB seguirá siendo opcional y regenerable. Una vista rota no se utilizará
para inferir la inexistencia de los Parquet.

## 12. Comandos de verificación ejecutados

Lectura completa de requisitos y contratos:

```powershell
Get-Content -LiteralPath "AGENTS.md" -Encoding utf8
Get-Content -LiteralPath "docs/CODEX_SEC_DATA_HANDOFF.md" -Encoding utf8
Get-Content -LiteralPath `
  "configs/data_sources/sec_fundamentals_contract.yaml" -Encoding utf8
```

Resolución literal y existencia de rutas:

```powershell
$root = "C:\Users\dgall\Desktop\TFM_LOCAL\NUEVA TFM\DATA_FUNDAMENTAL_EXTRACTOR"
$scope = "energy_utilities_sec_fmp_validation_2000_2026"
$pit = "sp500_energy_utilities_pit_2000"

Get-Item -LiteralPath `
  "$root\data\processed\$scope\model_interface\fundamental_features_event_pit.parquet"
Get-Item -LiteralPath `
  "$root\data\processed\$scope\model_interface\model_feature_contract.json"
Get-Item -LiteralPath `
  "$root\data\interim\$scope\universe\model_eligible_universe_pit.parquet"
Get-Item -LiteralPath `
  "$root\data\interim\$pit\universe\universe_membership_pit.parquet"
Get-Item -LiteralPath `
  "$root\data\processed\$scope\quality\model_interface_validation_report.json"
Get-Item -LiteralPath `
  "$root\data\processed\$scope\quality\final_certification_report.json"
```

La auditoría se ejecutó con:

```powershell
@'
from pathlib import Path
import hashlib, json, sys
import pyarrow.parquet as pq

# Constantes literales ROOT, SCOPE y PIT de la sección 7.0.
# Path.resolve(strict=True) para cada asset.
# pq.ParquetFile(path).metadata para shape/schema.
# pq.read_table(path, columns=[...]) para rango, ticker y CIK.
# json.loads(path.read_text(encoding="utf-8")) para contrato y quality gates.
# hashlib.sha256() en streaming para lineage.
# No se invoca ninguna función de escritura.
'@ | py -3.14 -
```

La ruta legado se verificó directamente, sin volver a buscar candidatos:

```powershell
Get-Item -LiteralPath `
  "C:\Users\dgall\Desktop\Master_MIAX_14\TFM\data\processed\features\features_fundamental_by_filing.parquet"
```

## 13. Garantía de no modificación

La auditoría utilizó exclusivamente:

- `Get-Content`;
- `Get-Item`;
- `Path.resolve(strict=True)`;
- `Path.stat`;
- `Path.read_text`;
- `pyarrow.parquet.ParquetFile`;
- `pyarrow.parquet.read_table`;
- lectura binaria para SHA-256.

No se ejecutó ninguna escritura, conversión, copia, regeneración o consulta
DuckDB sobre `TFM_LOCAL` ni sobre el proyecto legado `Master_MIAX_14/TFM`.
Los hashes y `mtime_ns` se capturaron antes de editar esta documentación y se
compararon de nuevo antes de publicar la PR con un script Python read-only que
abrió por ruta literal los 12 artefactos inventariados, recalculó SHA-256 y
contrastó cada `st_mtime_ns`. Resultado:

```text
SEC_CERTIFIED_ASSERTIONS=PASS
SOURCE_FILES_UNCHANGED=12/12
```

## 14. Fuentes no SEC pendientes

Siguen fuera de esta corrección:

- registry de las 18 variables macro;
- datos ALFRED/FRED con vintages;
- datos EIA con metadata de publicación;
- precios de XLE, XLU, SPY y anchors;
- temperatura, HDD/CDD y EIA-930.

No se inspeccionaron porque el usuario limitó esta repetición a la parte SEC de
la Fase 0.

## 15. Riesgos vigentes

| Prioridad | Riesgo | Tratamiento requerido |
|---|---|---|
| Alta | El nombre solicitado `sec_fundamentals.yaml` no coincide con el archivo local `sec_fundamentals_contract.yaml` | Confirmar nombre canónico antes de Fase 1; no duplicarlo |
| Alta | Python 3.11 no tiene todavía las dependencias | Bootstrap explícito cuando se autorice Fase 1 |
| Alta | GitHub privado no permite protección con el plan actual | GitHub Pro o visibilidad pública tras auditoría |
| Alta | Fuentes macro/mercado aún no auditadas | Resolver en sus fases, sin afectar esta certificación SEC |
| Media | Scope computacional amplio | Mantener MVP y smoke runs |

## 16. Resultado de la corrección SEC

- Interfaz certificada encontrada y validada: **sí**.
- Shape 3.533 × 137: **confirmado**.
- Allowlist de 95 features: **confirmada, completa y sin duplicados**.
- Universo elegible: **confirmado**.
- Membresía PIT 145 × 30 en el scope correcto: **confirmada**.
- `model_readiness=ELIGIBLE_WITH_WARNINGS`, cero errores: **confirmado**.
- Certificación final `CERTIFIED`: **confirmada**.
- Artefacto 3.181 × 24: **identificado y excluido**.
- DuckDB usado como fuente: **no**.
- Datos TFM modificados: **no**.
- Fase 1 iniciada: **no**.

La ADR permanece en estado **Propuesta** y se requiere aprobación explícita
antes de cualquier avance.
