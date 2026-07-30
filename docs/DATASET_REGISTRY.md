# Registro de datasets

- Fecha de actualización: 2026-07-30
- Fase actual: Fase 3 en selección final
- Regla: una entrada `planned` o `validated_in_memory` no es un dataset
  certificado ni autoriza su descarga.

| Dataset | Estado | Ruta prevista o canónica | Fuente | Cobertura/shape/hash | Modo de vintage | Snapshot | Manifest | Licencia/uso | Responsable | Siguiente validación |
|---|---|---|---|---|---|---|---|---|---|---|
| Interfaz fundamental SEC certificada | `CERTIFIED_READ_ONLY` | `${SEC_FUNDAMENTALS_ROOT}/data/processed/${SEC_SCOPE}/model_interface/fundamental_features_event_pit.parquet` | SEC/EDGAR, producto certificado externo | 3.533 × 137; 2009-05-07–2026-01-23; SHA-256 `AC3FAF67AB971AAB49C44C3251B7E044E62F86579B34AF54E6DB1D7BDCAE1EE4` | event PIT certificado | Sí, externo; no versionado aquí | Sí, contrato y quality reports externos | filings públicos; conservar atribución y contrato | responsable de la base | Revalidar read-only al iniciar Fase 4, no antes |
| Contrato de features SEC | `CERTIFIED_READ_ONLY` | `${SEC_FUNDAMENTALS_ROOT}/data/processed/${SEC_SCOPE}/model_interface/model_feature_contract.json` | pipeline SEC certificado | allowlist de 95 features | n/a | Sí, externo | Sí | contrato interno del producto SEC | responsable de la base | Verificar hash y allowlist al iniciar Fase 4 |
| Validación ALFRED estricta en memoria | `TECHNICALLY_VALIDATED_NO_DATASET` | `data/processed/macro/strict_historical_vintages/` | FRED/ALFRED | seis series; 15.491 × 27 en auditoría en memoria; sin archivo | `strict_historical_vintages` | No | No | datos públicos de fuentes citadas por FRED | responsable de la base | Mantener como extensión; no usar como gate del taller |
| Seis series FRED técnicamente válidas | `CANDIDATES_NOT_CERTIFIED` | por asignar al dataset global nativo | FRED: `ICSA`, `CPILFESL`, `INDPRO`, `TCU`, `PAYEMS`, `GDPC1` | metadata y schemas live validados; dataset no persistido | obligatorio futuro: `release_aware_latest_vintage`; strict opcional | No | No | fuente original citada por FRED | equipo B5-T1 | Aprobar cuáles forman parte de las 15 |
| Cuatro códigos Energy usados como FRED | `REJECTED_AS_FRED_CODE` | ninguna | FRED rechazó `WCESTUS1`, `WCRFPUS2`, `WPULEUS3`, `WGTSTUS1` | HTTP 400: series inexistentes en FRED | n/a | No | No | n/a | equipo B5-T1 | Mantener el rechazo FRED; algunos códigos son facets válidos solo en EIA |
| Candidatas EIA Energy | `LIVE_METADATA_AND_SAMPLE_VALIDATED` | dataset histórico inexistente; rutas API en `docs/MACRO_SELECTION_PROPOSAL.md` | EIA API v2: E01–E06 | metadata 200; diez filas numéricas y cero nulos por candidata; coberturas 1982/1983/1990/1990/2010/1997– | futuro `release_aware_latest_vintage` | No | No | datos públicos EIA; respetar términos y atribución | equipo B5-T1 | Aprobar E01, E02, E05, E06 y suplentes E03/E04 |
| Candidatas EIA Utilities | `LIVE_METADATA_AND_SAMPLE_VALIDATED` | dataset histórico inexistente; rutas API en `docs/MACRO_SELECTION_PROPOSAL.md` | EIA API v2: U01, U02, U06, U07 | metadata 200; diez filas numéricas y cero nulos; U01/U02/U06 desde 2001, U07 desde 2019 | futuro `release_aware_latest_vintage` | No | No | datos públicos EIA; respetar términos y atribución | equipo B5-T1 | Aprobar U01, U02, U06; mantener U07 fuera por cobertura |
| Macro global nativa | `PLANNED_NOT_SELECTED` | `data/processed/macro/global_native.parquet` | FRED/BEA/BLS/Federal Reserve, por aprobar | sin shape, hash ni cobertura congelada | `release_aware_latest_vintage` | No | No | por confirmar por serie | equipo B5-T1 | Aprobar variables globales |
| Macro Energy nativa | `PLANNED_NOT_SELECTED` | `data/processed/macro/energy_native.parquet` | EIA/FRED, por aprobar | propuesta E01/E02/E05/E06/E08; sin dataset, shape ni hash | `release_aware_latest_vintage` | No | No | por confirmar por serie | equipo B5-T1 | Aprobar selección y huecos iniciales E05/E08 |
| Macro Utilities nativa | `PLANNED_NOT_SELECTED` | `data/processed/macro/utilities_native.parquet` | EIA/FRED/BEA, por aprobar | propuesta U01/U02/U03/U05/U06; sin dataset, shape ni hash | `release_aware_latest_vintage` | No | No | por confirmar por serie | equipo B5-T1 | Aprobar sustitución U04→U06 |

## Garantías actuales

- No hay snapshot macro compartible.
- No hay manifest macro certificado.
- No hay dataset macro versionado.
- Las muestras EIA se procesaron solo en memoria y no constituyen snapshots.
- La interfaz SEC no se ha abierto ni modificado durante la realineación.
- `configs/data/macro_mvp.yaml` conserva el estado histórico y no representa
  todavía la futura selección de 15 variables.
