# Registro de datasets

- Fecha de actualización: 2026-07-31
- Fase actual: Fase 6 certificada en rama; pendiente de PR, CI y merge
- Regla: datos completos y outputs permanecen locales e ignorados; Git conserva
  configuración, código, tests, documentación y muestras pequeñas permitidas.

| Dataset | Estado | Ruta canónica | Fuente | Cobertura/shape/hash | Siguiente validación |
|---|---|---|---|---|---|
| Interfaz SEC certificada | `READ_ONLY_UNCHANGED` | `${SEC_FUNDAMENTALS_ROOT}/data/processed/${SEC_SCOPE}/model_interface/fundamental_features_event_pit.parquet` | SEC/EDGAR externo | 3.533 × 137; SHA `ac3faf67…1ee4` | Fuente congelada por hash |
| Contrato SEC | `READ_ONLY_UNCHANGED` | `${SEC_FUNDAMENTALS_ROOT}/data/processed/${SEC_SCOPE}/model_interface/model_feature_contract.json` | pipeline SEC certificado | allowlist 95; SHA `dc3f112e…ce6` | Contrato congelado por hash |
| Macro global | `CERTIFIED_LOCAL_IGNORED_PHASE_CLOSED` | `data/processed/macro/native/macro_global_native.parquet` | FRED | 1.476 × 28; SHA `a75a7adb…e76` | Fase 3 fusionada |
| Macro Energy | `CERTIFIED_LOCAL_IGNORED_PHASE_CLOSED` | `data/processed/macro/native/macro_energy_native.parquet` | EIA/FRED | 2.896 × 28; SHA `8e5836d7…b18` | Fase 3 fusionada |
| Macro Utilities | `CERTIFIED_LOCAL_IGNORED_PHASE_CLOSED` | `data/processed/macro/native/macro_utilities_native.parquet` | EIA/FRED | 825 × 28; SHA `be8d9241…c26` | Fase 3 fusionada |
| Fundamentales Energy | `CERTIFIED_LOCAL_IGNORED_PHASE_CLOSED` | `data/processed/fundamentals/native/fundamentals_energy_native.parquet` | interfaz SEC | 3.456 × 30; SHA `679bf4e5…343` | Fase 4 fusionada |
| Fundamentales Utilities | `CERTIFIED_LOCAL_IGNORED_PHASE_CLOSED` | `data/processed/fundamentals/native/fundamentals_utilities_native.parquet` | interfaz SEC | 3.531 × 30; SHA `53a24cbb…982` | Fase 4 fusionada |
| Muestra fundamental | `PUBLIC_SAMPLE_VERSIONED` | `data/sample/fundamentals_pilot_sample.csv` | SEC público | 120 filas; SHA `0035099d…7f0` | Cerrada con Fase 4 |
| Precios EOD | `CERTIFIED_LOCAL_IGNORED_PHASE_CLOSED` | `data/processed/market/native/market_prices_daily.parquet` | Tiingo EOD | 60.585 × 23; SHA `51a3d9f8…ccd` | Fase 5 fusionada mediante PR #7 |
| Acciones corporativas | `CERTIFIED_LOCAL_IGNORED_PHASE_CLOSED` | `data/processed/market/native/market_corporate_actions.parquet` | Tiingo EOD | 972 × 23; SHA `a3d3181b…577c` | Fase 5 fusionada mediante PR #7 |
| Calendario de decisión | `CERTIFIED_LOCAL_IGNORED_PHASE_CLOSED` | `data/processed/market/native/decision_calendar_nyse.parquet` | XNYS/XNAS | 4.039 × 6; SHA `88ad950e…6a3` | Fase 5 fusionada mediante PR #7 |
| Targets de mercado | `CERTIFIED_LOCAL_IGNORED_PHASE_CLOSED` | `data/processed/market/targets/market_targets_20d.parquet` | `adjClose` | 48.468 × 12; SHA `611751ec…8cd` | Fase 5 fusionada mediante PR #7 |
| Muestra de targets | `PUBLIC_SAMPLE_VERSIONED` | `data/sample/market_targets_sample.csv` | target derivado | 24 × 12 | Cerrada con Fase 5 |
| Panel original wide | `CERTIFIED_LOCAL_IGNORED_PENDING_PR` | `data/processed/panel/original/panel_original_asof.parquet` | macro + fundamentales + mercado | 48.468 × 395; SHA `6368e793…a44` | PR y CI de Fase 6 |
| Quality del panel | `CERTIFIED_LOCAL_IGNORED_PENDING_PR` | `data/processed/panel/original/panel_original_quality.json` | builder as-of | 0 PIT; 0 contaminación | PR y CI de Fase 6 |
| Manifest del panel | `CERTIFIED_LOCAL_IGNORED_PENDING_PR` | `data/processed/panel/original/panel_original_manifest.json` | builder as-of | hashes de 8 inputs y 3 outputs | PR y CI de Fase 6 |
| Diccionario del panel | `CERTIFIED_LOCAL_IGNORED_PENDING_PR` | `data/processed/panel/original/panel_original_column_dictionary.json` | registry 1.0.0 | 395 roles de columna; SHA `c703f067…91dc` | PR y CI de Fase 6 |
| Muestra del panel | `PUBLIC_SAMPLE_VERSIONED_PENDING_PR` | `data/sample/panel_original_sample.csv` | panel derivado | 24 × 16 | Revisar PR de Fase 6 |

## Garantías vigentes

- Los datasets nativos de macro y fundamentales permanecen separados y sin
  interpolar; el panel es un producto derivado de estado conocido por sesión.
- Macro global se comparte; cada empresa recibe solo la macro de su sector.
- Fundamentales se seleccionan por disponibilidad, periodo y versión; los
  restatements no actúan antes de `available_at_ts`.
- Los 720 labels inválidos permanecen en la rejilla y son excluibles downstream.
- Los niveles de precios son `trace_only`; los targets son `label`.
- `.env`, secretos, respuestas raw, DuckDB y datos completos no se versionan.
- Tiingo exige regeneración individual; no se redistribuyen sus históricos.
