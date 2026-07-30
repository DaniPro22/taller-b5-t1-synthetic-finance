# Registro de datasets

- Fecha de actualización: 2026-07-30
- Fase actual: Fase 3 cerrada; Fase 4 en auditoría read-only
- Regla: los datos y outputs permanecen locales e ignorados; Git solo conserva
  configuración, código, tests y documentación.

| Dataset | Estado | Ruta canónica | Fuente | Cobertura/shape/hash | Modo de vintage | Snapshot | Manifest | Responsable | Siguiente validación |
|---|---|---|---|---|---|---|---|---|---|
| Interfaz fundamental SEC certificada | `REVALIDATED_READ_ONLY` | `${SEC_FUNDAMENTALS_ROOT}/data/processed/${SEC_SCOPE}/model_interface/fundamental_features_event_pit.parquet` | SEC/EDGAR, producto certificado externo | 3.533 × 137; 70 tickers; 73 CIK; 2009-05-07–2026-01-23; SHA-256 `AC3FAF67AB971AAB49C44C3251B7E044E62F86579B34AF54E6DB1D7BDCAE1EE4` | event PIT certificado | Sí, externo; no versionado aquí | Sí, externo | responsable de la base | Aprobar propuesta 12 × 10 |
| Contrato de features SEC | `REVALIDATED_READ_ONLY` | `${SEC_FUNDAMENTALS_ROOT}/data/processed/${SEC_SCOPE}/model_interface/model_feature_contract.json` | pipeline SEC certificado | allowlist de 95 features únicas y presentes | n/a | Sí, externo | Sí, externo | responsable de la base | Congelar solo tras aprobación humana |
| Macro global nativa | `CERTIFIED_LOCAL_IGNORED_PHASE_CLOSED` | `data/processed/macro/native/macro_global_native.parquet` | FRED y fuentes oficiales subyacentes | 1.476 × 28; cinco series; SHA-256 `a75a7adb75b297e39058ce3ae34dc76b3503d9a0e178aed711006c85b7733e76` | `release_aware_latest_vintage` | Sí, local e ignorado | Sí, manifest local e ignorado | equipo B5-T1 | Fase 3 fusionada mediante PR #5 |
| Macro Energy nativa | `CERTIFIED_LOCAL_IGNORED_PHASE_CLOSED` | `data/processed/macro/native/macro_energy_native.parquet` | EIA API v2 y FRED | 2.896 × 28; cinco series; SHA-256 `8e5836d73d4466cc49fd67e6de27019064b3e91448e7d0ab277f03aa5a572b18` | `release_aware_latest_vintage` | Sí, local e ignorado | Sí, manifest local e ignorado | equipo B5-T1 | Fase 3 fusionada mediante PR #5 |
| Macro Utilities nativa | `CERTIFIED_LOCAL_IGNORED_PHASE_CLOSED` | `data/processed/macro/native/macro_utilities_native.parquet` | EIA API v2, FRED y fuentes oficiales subyacentes | 825 × 28; cinco series; SHA-256 `be8d9241c9fbbc55ea41f93032ef8e344feb65bacc5c27f858f618427c9c7c26` | `release_aware_latest_vintage` | Sí, local e ignorado | Sí, manifest local e ignorado | equipo B5-T1 | Fase 3 fusionada mediante PR #5 |
| Auditoría fundamental SEC | `AUDIT_VALIDATED_PROPOSAL_NOT_FROZEN` | no genera dataset final | interfaz SEC certificada read-only | 43.614 eventos-feature; 14 candidatas; ranking train-only; propuesta 6/6 y 10 magnitudes | event PIT certificado | No | `docs/FUNDAMENTALS_AUDIT.md` | equipo B5-T1 | Aprobar o corregir propuesta |
| Quality macro nativo | `CERTIFIED_LOCAL_IGNORED` | `data/processed/macro/native/macro_native_quality.json` | pipeline común | status `CERTIFIED`; 15/15; 0 fallos, nulos, duplicados, interpolación y filas diarias | mismo registry `0.2.0` | Sí, local e ignorado | n/a | equipo B5-T1 | Revisar warnings en PR |
| Manifest macro nativo | `CERTIFIED_LOCAL_IGNORED` | `data/processed/macro/native/macro_native_manifest.json` | pipeline común | cinco artefactos declarados; hashes y shapes de los tres Parquet | `release_aware_latest_vintage` | Sí, local e ignorado | Sí, local e ignorado | equipo B5-T1 | Revisar reproducibilidad en PR |
| Validación ALFRED estricta en memoria | `TECHNICALLY_VALIDATED_NO_DATASET` | `data/processed/macro/strict_historical_vintages/` | FRED/ALFRED | seis series; soporte preservado; sin archivo activo | `strict_historical_vintages` | No | No | responsable de la base | Extensión futura; no bloquea el taller |
| Cuatro códigos Energy usados como FRED | `REJECTED_AS_FRED_CODE` | ninguna | FRED rechazó `WCESTUS1`, `WCRFPUS2`, `WPULEUS3`, `WGTSTUS1` | no existen como series FRED; E01/E02 son facets válidos EIA | n/a | No | No | equipo B5-T1 | Conservar lineage y no reutilizar como FRED |

## Garantías actuales

- Los tres datasets conservan frecuencia semanal, mensual o trimestral.
- No hay interpolación ni expansión diaria.
- Los grupos global, Energy y Utilities permanecen separados.
- No se integraron datos macro con fundamentales.
- Los cinco outputs están ignorados por `.gitignore`.
- `.env`, secretos, respuestas raw y datos descargados no están versionados.
