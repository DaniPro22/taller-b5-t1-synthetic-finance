# Registro de datasets

- Fecha de actualización: 2026-07-31
- Fase actual: Fase 5 en auditoría; ADR y registry de mercado no congelados
- Regla: datos completos y outputs permanecen locales e ignorados; Git conserva
  configuración, código, tests, documentación y muestras pequeñas permitidas.

| Dataset | Estado | Ruta canónica o prevista | Fuente | Cobertura/shape/hash | Snapshot/manifest | Siguiente validación |
|---|---|---|---|---|---|---|
| Interfaz SEC certificada | `READ_ONLY_UNCHANGED` | `${SEC_FUNDAMENTALS_ROOT}/data/processed/${SEC_SCOPE}/model_interface/fundamental_features_event_pit.parquet` | SEC/EDGAR externo | 3.533 × 137; 70 tickers; 73 CIK; SHA `ac3faf67ab971aab49c44c3251b7e044e62f86579b34af54e6db1d7bdcae1ee4` | externo; no versionado | Fuente congelada por hash |
| Contrato SEC | `READ_ONLY_UNCHANGED` | `${SEC_FUNDAMENTALS_ROOT}/data/processed/${SEC_SCOPE}/model_interface/model_feature_contract.json` | pipeline SEC certificado | allowlist 95; SHA `dc3f112ea440f4f2ceca27d9e7a41836ffa6253bdb0dcccf26c83dfaad980ce6` | externo | Contrato congelado por hash |
| Macro global | `CERTIFIED_LOCAL_IGNORED_PHASE_CLOSED` | `data/processed/macro/native/macro_global_native.parquet` | FRED | 1.476 × 28; SHA `a75a7adb75b297e39058ce3ae34dc76b3503d9a0e178aed711006c85b7733e76` | local + manifest | Fase 3 fusionada |
| Macro Energy | `CERTIFIED_LOCAL_IGNORED_PHASE_CLOSED` | `data/processed/macro/native/macro_energy_native.parquet` | EIA/FRED | 2.896 × 28; SHA `8e5836d73d4466cc49fd67e6de27019064b3e91448e7d0ab277f03aa5a572b18` | local + manifest | Fase 3 fusionada |
| Macro Utilities | `CERTIFIED_LOCAL_IGNORED_PHASE_CLOSED` | `data/processed/macro/native/macro_utilities_native.parquet` | EIA/FRED | 825 × 28; SHA `be8d9241c9fbbc55ea41f93032ef8e344feb65bacc5c27f858f618427c9c7c26` | local + manifest | Fase 3 fusionada |
| Fundamentales Energy | `CERTIFIED_LOCAL_IGNORED_PHASE_CLOSED` | `data/processed/fundamentals/native/fundamentals_energy_native.parquet` | interfaz SEC | 3.456 × 30; 6 empresas; 10 features; SHA `679bf4e5a1ef037bb946bb87dc369c5e848c2b4860e17c71c025cd59d329f343` | local + manifest | Fase 4 fusionada mediante PR #6 |
| Fundamentales Utilities | `CERTIFIED_LOCAL_IGNORED_PHASE_CLOSED` | `data/processed/fundamentals/native/fundamentals_utilities_native.parquet` | interfaz SEC | 3.531 × 30; 6 empresas; 10 features; SHA `53a24cbb7295ee908038e007faa940a7c68f3494e7fdca23ca10669288a7e982` | local + manifest | Fase 4 fusionada mediante PR #6 |
| Quality fundamental | `CERTIFIED_LOCAL_IGNORED_PHASE_CLOSED` | `data/processed/fundamentals/native/fundamentals_native_quality.json` | exportador común | 120 controles; SHA `9f3fef8fd65bdaf17f19996e857fe1c543e2c452f7564fbe56c0b8a76800a34b` | local | Fase 4 fusionada mediante PR #6 |
| Manifest fundamental | `CERTIFIED_LOCAL_IGNORED_PHASE_CLOSED` | `data/processed/fundamentals/native/fundamentals_native_manifest.json` | exportador común | SHA `7c9720509823c231b52bdec046aa7577b5ae4b44e24f855a48e788e24dfcab1e` | local | Fase 4 fusionada mediante PR #6 |
| Muestra fundamental | `PUBLIC_SAMPLE_VERSIONED` | `data/sample/fundamentals_pilot_sample.csv` | SEC público | 120 filas; SHA `0035099d25537a2aae968b9e46bc588589b35a06093d1b6c486a98931b4547f0` | Git | Cerrada con Fase 4 |
| Precios EOD de 15 símbolos | `METADATA_AND_SAMPLE_VALIDATED_NOT_BUILT` | `data/processed/market/native/market_prices_native.parquet` (prevista) | Tiingo EOD | metadata + 160 filas consultadas en memoria; 15/15 cubren cutoff | ninguno | Aceptar ADR 0004 y descargar historia completa |
| Targets de 12 empresas | `PURE_MATH_VALIDATED_NOT_BUILT` | `data/processed/market/targets/market_targets_20d.parquet` (prevista) | derivados de `adjClose` | fórmulas y fronteras probadas con fixtures | ninguno | Aceptar ADR 0004 y construir desde snapshot completo |

## Auditoría live de mercado

- Metadata: 15 respuestas HTTP 200.
- Muestra inicial: cinco sesiones por símbolo, 2010-01-04–2010-01-08.
- Muestra reciente: cinco sesiones por símbolo, 2025-12-15–2025-12-19.
- Total consultado: 160 filas de precios, únicamente en memoria (incluye diez
  sesiones adicionales para continuidad de CTRA alrededor del cambio de
  nombre/ticker).
- Campos por fila: 13; nulos detectados: 0.
- No se guardó snapshot, raw response, manifest ni output.
- La cobertura completa y sus gaps aún no están certificados.

## Garantías

- Macro conserva frecuencia semanal, mensual o trimestral.
- Fundamentales conserva frecuencia de filing trimestral.
- No hay interpolación, expansión diaria ni panel as-of.
- No se integraron macro, fundamentales y mercado.
- `.env`, secretos, respuestas raw, DuckDB y datos completos no están
  versionados.
- La ADR 0004 y el registry de 15 símbolos siguen sin congelar.
