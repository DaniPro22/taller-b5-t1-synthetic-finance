# Registro de datasets

- Fecha de actualización: 2026-08-10
- Estado: Fases 0–11 completadas; contrato generativo 2.0.1 y downstream común congelados
- Frontera: Fase 12 es individual y parte de `v0.1.0-common-base`; test `sealed_not_evaluated`
- Regla: los datos completos permanecen locales e ignorados. Git conserva
  configuración, código, tests, documentación, hashes y muestras permitidas.

| Dataset | Estado | Ruta canónica | Fuente | Cobertura/shape/hash | Siguiente validación |
|---|---|---|---|---|---|
| Interfaz SEC certificada | `READ_ONLY_UNCHANGED` | `${SEC_FUNDAMENTALS_ROOT}/data/processed/${SEC_SCOPE}/model_interface/fundamental_features_event_pit.parquet` | SEC/EDGAR | 3.533 × 137; `ac3faf67…1ee4` | Fuente congelada por hash |
| Contrato SEC | `READ_ONLY_UNCHANGED` | `${SEC_FUNDAMENTALS_ROOT}/data/processed/${SEC_SCOPE}/model_interface/model_feature_contract.json` | SEC certificado | allowlist 95; `dc3f112e…ce6` | Contrato congelado |
| Macro global | `CERTIFIED_LOCAL_IGNORED_PHASE_CLOSED` | `data/processed/macro/native/macro_global_native.parquet` | FRED | 1.476 × 28; `a75a7adb…e76` | Fase 3 cerrada |
| Macro Energy | `CERTIFIED_LOCAL_IGNORED_PHASE_CLOSED` | `data/processed/macro/native/macro_energy_native.parquet` | EIA/FRED | 2.896 × 28; `8e5836d7…b18` | Fase 3 cerrada |
| Macro Utilities | `CERTIFIED_LOCAL_IGNORED_PHASE_CLOSED` | `data/processed/macro/native/macro_utilities_native.parquet` | EIA/FRED | 825 × 28; `be8d9241…c26` | Fase 3 cerrada |
| Fundamentales Energy | `CERTIFIED_LOCAL_IGNORED_PHASE_CLOSED` | `data/processed/fundamentals/native/fundamentals_energy_native.parquet` | interfaz SEC | 3.456 × 30; `679bf4e5…343` | Fase 4 cerrada |
| Fundamentales Utilities | `CERTIFIED_LOCAL_IGNORED_PHASE_CLOSED` | `data/processed/fundamentals/native/fundamentals_utilities_native.parquet` | interfaz SEC | 3.531 × 30; `53a24cbb…982` | Fase 4 cerrada |
| Precios EOD | `CERTIFIED_LOCAL_IGNORED_PHASE_CLOSED` | `data/processed/market/native/market_prices_daily.parquet` | Tiingo EOD | 60.585 × 23; `51a3d9f8…ccd` | Fase 5 cerrada |
| Calendario de decisión | `CERTIFIED_LOCAL_IGNORED_PHASE_CLOSED` | `data/processed/market/native/decision_calendar_nyse.parquet` | XNYS/XNAS | 4.039 × 6; `88ad950e…6a3` | Fase 5 cerrada |
| Targets de mercado | `CERTIFIED_LOCAL_IGNORED_PHASE_CLOSED` | `data/processed/market/targets/market_targets_20d.parquet` | `adjClose` | 48.468 × 12; `611751ec…8cd` | Fase 5 cerrada |
| Panel original wide | `CERTIFIED_LOCAL_IGNORED_PHASE_CLOSED` | `data/processed/panel/original/panel_original_asof.parquet` | macro + fundamentales + mercado | 48.468 × 395; `6368e793…a44` | Fase 6 fusionada mediante PR #8 |
| Diccionario del panel | `CERTIFIED_LOCAL_IGNORED_PHASE_CLOSED` | `data/processed/panel/original/panel_original_column_dictionary.json` | registry 1.0.0 | 395 roles; `c703f067…91dc` | Fuente de verdad de roles |
| Panel transformado | `CERTIFIED_LOCAL_IGNORED_PHASE_CLOSED` | `data/processed/transforms/panel_transformed.parquet` | panel original | 48.468 × 145; `c060875b…bc38` | Fase 7 cerrada por PR #9 |
| Estado de transformaciones | `CERTIFIED_LOCAL_IGNORED_PHASE_CLOSED` | `data/processed/transforms/panel_transform_state.json` | fit train-only | 138 scalers; `63dc7ef8…23d4` | Fase 7 cerrada |
| Índice generativo | `CERTIFIED_LOCAL_IGNORED_PHASE_CLOSED` | `data/processed/windows/generative_window_index.parquet` | panel transformado | 1.968 × 11; `f24141bf…6117` | Entrada futura; no consumida en Fase 8 |
| Índice downstream | `CERTIFIED_LOCAL_IGNORED_PHASE_CLOSED` | `data/processed/windows/downstream_window_index.parquet` | panel transformado | 45.144 × 15; `a848248a…c733` | Consumir después de generación |
| Verdad diaria benchmark | `CERTIFIED_LOCAL_IGNORED_PHASE_CLOSED` | `data/processed/benchmark/benchmark_truth_daily.parquet` | Tiingo `adjClose` | 59.985 × 6; `53c92ed5…b1c4` | Evaluación futura únicamente |
| Inputs benchmark | `CERTIFIED_LOCAL_IGNORED_PHASE_CLOSED` | `data/processed/benchmark/masked_daily_benchmark.parquet` | retorno causal enmascarado | 179.955 × 6; `c0e6916c…8c8e` | Fase 7 cerrada |
| Máscaras benchmark | `CERTIFIED_LOCAL_IGNORED_PHASE_CLOSED` | `data/processed/benchmark/benchmark_masks.parquet` | calendario determinista | 179.955 × 6; `e729feb7…0d2e` | Congeladas para todos los métodos |
| Manifest test benchmark | `FROZEN_LOCAL_IGNORED_PHASE_CLOSED` | `data/processed/benchmark/benchmark_test_manifest.json` | config Fase 7 | identidad `64b652e6…fbc9` | No regenerar durante tuning |
| Resultados de fixtures de constraints | `CERTIFIED_LOCAL_IGNORED_PHASE_CLOSED` | `data/processed/constraints/projection_fixture_results.parquet` | registries congelados + fixtures | 15 escenarios; 15 passed | Fase 8 cerrada por PR #10 |
| Quality de constraints | `CERTIFIED_LOCAL_IGNORED_PHASE_CLOSED` | `data/processed/constraints/constraint_quality.json` | motor de proyección | 25/25; cero gates fallidos | Fase 8 cerrada |
| Manifest de constraints | `CERTIFIED_LOCAL_IGNORED_PHASE_CLOSED` | `data/processed/constraints/constraint_manifest.json` | configs 1.0.0 | hashes y lineage, sin datos productivos | Consumir desde interfaz común |
| Quality interfaz generativa | `CERTIFIED_LOCAL_IGNORED_CONTRACT_2_0_1` | `data/processed/models/interface/generator_contract_quality.json` | fixtures + contrato 2.0.1 | cuatro slots; gates de seguridad; schemas invariantes | Metadata local, sin muestras |
| Manifest interfaz generativa | `CERTIFIED_LOCAL_IGNORED_PHASE_9` | `data/processed/models/interface/generator_contract_manifest.json` | materializador + probe NumPy | hashes y lineage | Fase 9 cerrada por PR #11 |
| Smoke interfaz generativa | `CERTIFIED_LOCAL_IGNORED_PHASE_9` | `data/processed/models/interface/contract_smoke_results.json` | fixture pequeño | `[2,3,28]` → `[2,2,3,25]` | No es dato sintético productivo |
| Índice generativo civil | `CERTIFIED_LOCAL_IGNORED_PHASE_10` | `data/processed/windows/civil_generative_window_index.parquet` | splits + calendario civil | 2.040 × 11; train 1.260, validation 312, test 468; semantic `cc9ebedc…6389`; Parquet `4f45bab6…d13c` | Entrada del baseline y futuros generadores |
| Calibración baseline | `CERTIFIED_LOCAL_IGNORED_PHASE_10` | `data/processed/models/baseline/baseline_calibration.json` | eventos oficiales train + validation | 12.184 eventos deduplicados; 2.269 evaluados; NLL gaussiana completa; `sqrt(horizon)`; multiplicador 4.0; `e013c647…0d4a` | Fase 10 cerrada por PR #12 |
| Smoke baseline causal/bridge | `CERTIFIED_LOCAL_IGNORED_PHASE_10` | `data/processed/models/baseline/baseline_smoke_results.json` | `baseline_simple` NumPy | `[1,365,28]` → `[2,1,365,25]`; dos modos × train/validation; test no materializado al revalidar Fase 11 | No es volumen experimental completo |
| Quality baseline | `CERTIFIED_LOCAL_IGNORED_PHASE_10` | `data/processed/models/baseline/baseline_quality.json` | materialización + calibración + constraints | certificación histórica 2.0.0; config/runtime actual 2.0.1 | Regenerar localmente bajo 2.0.1 antes del freeze cuando corresponda; no migrar checkpoint |
| Manifest baseline | `CERTIFIED_LOCAL_IGNORED_PHASE_10` | `data/processed/models/baseline/baseline_manifest.json` | configs y lineage congelados | hashes de inputs, outputs, transforms y constraints | Fase 10 cerrada |
| Panel simple causal | `SMOKE_ONLY_LOCAL_IGNORED_PHASE_10` | `data/processed/panel/simple/panel_simple_causal/` | causal train únicamente | conserva sample_id, modo, split y ticker | Fase experimental posterior |
| Schema downstream | `FROZEN_LOCAL_IGNORED_PHASE_11` | `data/processed/downstream/downstream_feature_schema.json` | contratos Fases 7–10 | 156 canales; semantic hash `713bcfb0…690`; file SHA separado | Congelado para mezclas |
| Selección downstream | `CERTIFIED_LOCAL_IGNORED_PHASE_11` | `data/processed/downstream/model_selection_results.parquet` | original train/validation | 54 filas; nueve candidatos × tres seeds × dos tareas | Fase 11 cerrada por PR #13 |
| Predicciones validation real-only | `CERTIFIED_LOCAL_IGNORED_PHASE_11` | `data/processed/downstream/real_only_validation_predictions.parquet` | candidatos seleccionados | validation únicamente | Test continúa sellado |

## Política compacta de metadata

La obligación histórica de metadata de `AGENTS.md` queda preservada mediante
resolución por grupo, sin duplicar cada manifest. Toda entrada certificada debe
poder resolver dataset/artefacto, fuente y condiciones de uso o licencia,
config/contrato autoritativo, comando de regeneración, owner, última validación
o commit certificador, estado y limitaciones conocidas.

Cuando el repositorio no registra centralmente un dato, se marca
`not centrally recorded`; no se infiere. Es deuda de handoff no bloqueante que
debe completarse cuando se prepare la release, no una autorización para
inventar licencias, fechas u owners.

| Grupo | Fuente/condiciones de uso | Autoridad y regeneración | Owner | Última validación | Limitaciones |
|---|---|---|---|---|---|
| Macro nativo | FRED/ALFRED y EIA; licencia/condiciones detalladas `not centrally recorded` | `configs/data/macro_mvp.yaml`; `build-macro-mvp`; [DATA_PIPELINE](DATA_PIPELINE.md#macro-nativo) | Common base team | Cierre de Fase 3; commit certificador `not centrally recorded` | `release_aware_latest_vintage`, no PIT histórico estricto |
| Fundamentales nativos | Interfaz SEC/EDGAR read-only; licencia/condiciones `not centrally recorded` | `configs/data/fundamentals_pilot.yaml`; `build-fundamentals-pilot`; [DATA_PIPELINE](DATA_PIPELINE.md#fundamentales-sec) | Common base team | Cierre de Fase 4; commit certificador `not centrally recorded` | Universo fijo, coverage y restatements |
| Mercado y targets | Tiingo EOD; históricos completos no redistribuibles según ADR 0004 | configs de mercado/targets; `build-market-targets`; [DATA_PIPELINE](DATA_PIPELINE.md#mercado-y-targets) | Common base team | Cierre de Fase 5; commit certificador `not centrally recorded` | Cutoff, aliases y calendario común |
| Panel PIT | Derivado; hereda condiciones de las fuentes | `configs/data/panel_original.yaml`; `build-original-panel`; [DATA_PIPELINE](DATA_PIPELINE.md#panel-original-as-of) | Common base team | PR #8 | No es fuente primaria; conserva filas target inválidas |
| Transforms y ventanas | Derivados; heredan condiciones de las fuentes | `configs/data/panel_transforms.yaml`, `configs/windows/common.yaml`; `build-common-windows`; [MODELING_PIPELINE](MODELING_PIPELINE.md#model-ready-transformations) | Common base team | PR #9 | Fit train-only; dos calendarios |
| Benchmark enmascarado | Tiingo EOD derivado; no redistribuir históricos completos | `configs/benchmark/masked_daily.yaml`; `build-masked-benchmark`; [MODELING_PIPELINE](MODELING_PIPELINE.md#masked-daily-benchmark) | Common base team | PR #9 | Verdad oculta separada; manifest test congelado |
| Constraints | Fixtures y registries congelados; sin licencia externa adicional | `configs/constraints/`; `validate-constraints`; [MODELING_PIPELINE](MODELING_PIPELINE.md#constraints-and-projection) | Common base team | PR #10 | Bridge no permitido downstream |
| Interfaz generativa | Fixtures contractuales; sin datos productivos | `configs/models/common_contract.yaml`; `validate-generator-contract`; [GENERATOR_INTERFACE](GENERATOR_INTERFACE.md) | Common base team | Contrato 2.0.1 | Carry feature-specific cerrado; ramas individuales desde `v0.1.0-common-base` |
| Baseline simple | Derivado de inputs certificados | `configs/models/baseline.yaml`; `build-simple-baseline`; [MODELING_PIPELINE](MODELING_PIPELINE.md#common-simple-baseline) | Common base team | PR #12 | Smoke, no experimento individual completo |
| Downstream | Original train/validation; test sellado | `configs/downstream/`; comandos downstream; [MODELING_PIPELINE](MODELING_PIPELINE.md#common-downstream) | Common base team | PR #13 | Coverage capex, overlap y cero métricas test |

## Garantías vigentes

- PR #9 cerró la Fase 7; transformaciones, ventanas y máscaras están fusionadas.
- El panel transformado conserva cardinalidad y labels, pero no registra targets
  ni niveles de precios dentro de `model_input_columns`.
- Los parámetros provienen solo de train; validation y test únicamente se
  transforman con esos parámetros.
- El embargo elimina las primeras 20 sesiones de validation y test de ventanas.
- Missing y no aplicabilidad permanecen separados mediante dos máscaras.
- La verdad diaria oculta vive en un artefacto distinto del input benchmark.
- `.env`, secretos, históricos completos y manifests de ejecución no se versionan.
- Fase 8 no consume datos locales, no genera datos sintéticos y no entrena modelos.
- PR #10 cerró la Fase 8 con CI Linux y Windows verde.
- PR #11 cerró la Fase 9 con el contrato 2.0.0 histórico; la remediación pre-release 2.0.1 supersede únicamente la semántica feature-specific del carry civil.
- Fase 10 conserva el índice XNYS de 252 sesiones con hash `f24141bf…6117` y
  añade un índice civil independiente de 365 días.
- El baseline se calibra con eventos oficiales train deduplicados; validation
  solo selecciona el multiplicador y test no participa en fit.
- La detección de constantes exige dispersión exactamente cero; una MAD cero
  con cambios oficiales no nulos activa el fallback robusto documentado.
- La identidad canónica del índice civil es su hash semántico ordenado; el hash
  binario Parquet se conserva de forma adicional y no gobierna reproducibilidad.
- Los percentiles NLL por dominio, constraint y feature, junto con la escala
  predictiva de cada evento, quedan auditados en la calibración local ignorada.
- Los cuatro slots avanzados permanecen stubs intactos.
- Fase 11 usa lectura filtrada PyArrow y conserva `test_status=sealed_not_evaluated`; no existen
  predicciones ni métricas de test.
- `configs/data/panel_transforms.yaml` es la autoridad ejecutable model-ready.
- La comparación principal usa el grid común de `EXPERIMENT_PROTOCOL.md`: 100/0, 75/25, 50/50 y 25/75 real/sintético; 0/100 es opcional.
- Fases 0–11 forman la base común; Fase 12 pertenece al trabajo individual.
- La deuda contractual del carry XNYS→`civil_daily` queda cerrada en el head
  2.0.1: config, materialización y tests usan la última observación válida por
  feature. La identidad contractual queda congelada en `v0.1.0-common-base`.
