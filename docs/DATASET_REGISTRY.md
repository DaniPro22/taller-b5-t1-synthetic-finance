# Registro de datasets

- Fecha de actualización: 2026-07-29
- Fase actual: Fase 3 en realineación
- Regla: una entrada `planned` o `validated_in_memory` no es un dataset
  certificado ni autoriza su descarga.

| Dataset | Estado | Ruta prevista o canónica | Fuente | Cobertura/shape/hash | Modo de vintage | Snapshot | Manifest | Licencia/uso | Responsable | Siguiente validación |
|---|---|---|---|---|---|---|---|---|---|---|
| Interfaz fundamental SEC certificada | `CERTIFIED_READ_ONLY` | `${SEC_FUNDAMENTALS_ROOT}/data/processed/${SEC_SCOPE}/model_interface/fundamental_features_event_pit.parquet` | SEC/EDGAR, producto certificado externo | 3.533 × 137; 2009-05-07–2026-01-23; SHA-256 `AC3FAF67AB971AAB49C44C3251B7E044E62F86579B34AF54E6DB1D7BDCAE1EE4` | event PIT certificado | Sí, externo; no versionado aquí | Sí, contrato y quality reports externos | filings públicos; conservar atribución y contrato | responsable de la base | Revalidar read-only al iniciar Fase 4, no antes |
| Contrato de features SEC | `CERTIFIED_READ_ONLY` | `${SEC_FUNDAMENTALS_ROOT}/data/processed/${SEC_SCOPE}/model_interface/model_feature_contract.json` | pipeline SEC certificado | allowlist de 95 features | n/a | Sí, externo | Sí | contrato interno del producto SEC | responsable de la base | Verificar hash y allowlist al iniciar Fase 4 |
| Validación ALFRED estricta en memoria | `TECHNICALLY_VALIDATED_NO_DATASET` | `data/processed/macro/strict_historical_vintages/` | FRED/ALFRED | seis series; 15.491 × 27 en auditoría en memoria; sin archivo | `strict_historical_vintages` | No | No | datos públicos de fuentes citadas por FRED | responsable de la base | Mantener como extensión; no usar como gate del taller |
| Seis series FRED técnicamente válidas | `CANDIDATES_NOT_CERTIFIED` | por asignar al dataset global nativo | FRED: `ICSA`, `CPILFESL`, `INDPRO`, `TCU`, `PAYEMS`, `GDPC1` | metadata y schemas live validados; dataset no persistido | obligatorio futuro: `release_aware_latest_vintage`; strict opcional | No | No | fuente original citada por FRED | equipo B5-T1 | Aprobar cuáles forman parte de las 15 |
| Cuatro códigos Energy usados como FRED | `REJECTED_AS_FRED_CODE` | ninguna | FRED rechazó `WCESTUS1`, `WCRFPUS2`, `WPULEUS3`, `WGTSTUS1` | HTTP 400: series inexistentes | n/a | No | No | n/a | equipo B5-T1 | Evaluar conceptos en EIA; no sustituir sin ADR |
| Macro global nativa | `PLANNED_NOT_SELECTED` | `data/processed/macro/global_native.parquet` | FRED/BEA/BLS/Federal Reserve, por aprobar | sin shape, hash ni cobertura congelada | `release_aware_latest_vintage` | No | No | por confirmar por serie | equipo B5-T1 | Aprobar variables globales |
| Macro Energy nativa | `PLANNED_NOT_SELECTED` | `data/processed/macro/energy_native.parquet` | EIA/FRED/Baker Hughes, por aprobar | sin shape, hash ni cobertura congelada | `release_aware_latest_vintage` | No | No | por confirmar por serie | equipo B5-T1 | Aprobar endpoints y facets Energy |
| Macro Utilities nativa | `PLANNED_NOT_SELECTED` | `data/processed/macro/utilities_native.parquet` | EIA/FRED/BEA/BLS, por aprobar | sin shape, hash ni cobertura congelada | `release_aware_latest_vintage` | No | No | por confirmar por serie | equipo B5-T1 | Aprobar endpoints/códigos Utilities |

## Garantías actuales

- No hay snapshot macro compartible.
- No hay manifest macro certificado.
- No hay dataset macro versionado.
- La interfaz SEC no se ha abierto ni modificado durante la realineación.
- `configs/data/macro_mvp.yaml` conserva el estado histórico y no representa
  todavía la futura selección de 15 variables.
