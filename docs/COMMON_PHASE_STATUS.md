# Estado de la fase común

- Fecha de actualización: 2026-07-31
- Rama: `feature/common-market-targets`
- Base: `2a77b02696c68f43ad87c932a45bd1aa785b26a8`
- PR #6: fusionada en `develop`

## Fases

| Fase | Estado |
|---|---|
| 0–3 | Terminadas y fusionadas |
| 4 — Fundamentales | Cerrada y fusionada mediante PR #6 |
| 5 — Mercado y targets | Activa: proveedor, cobertura y contrato en propuesta |
| 6 — Panel original | No iniciada |

No se ha implementado ningún modelo generativo avanzado.

## Primera subfase de Fase 5

- `TIINGO_API_KEY` detectada localmente sin exponerla.
- Tiingo End-of-Day validado mediante metadata y dos muestras de cinco sesiones
  por símbolo; no se descargaron históricos completos.
- Los 15 símbolos devolvieron HTTP 200, esquema de 13 campos y valores
  utilizables tanto al inicio común de 2010 como en diciembre de 2025.
- Todos los `startDate` preceden 2010-01-01 y todos los `endDate` observados
  superan 2026-01-23.
- Doce empresas propuestas como targets; XLE, XLU y SPY solo como benchmarks.
- `CTRA` queda como único símbolo de descarga. `COG` es un alias histórico
  documental del mismo CIK, pero el código actual del proveedor es otra
  entidad y no se concatena.
- Funciones puras de RV20 y retorno futuro implementadas y probadas.
- ADR 0004 permanece `Proposed`.
- Registry de mercado todavía no congelado.
- No existen datasets ni manifests de mercado.

## Estado de datos previos

- Macro nativo 5/5/5: cerrado y local ignorado.
- Fundamentales nativos 6/6 × 10: cerrados, certificados y locales ignorados.
- La fuente SEC permanece intacta.
- No existe panel diario, join macro–fundamentales–mercado ni targets
  productivos.

## Próxima acción

Revisar y aprobar o corregir la ADR de mercado, la cobertura de los 15
símbolos, los aliases y las fórmulas de targets. Solo después se podrá congelar
la configuración y descargar los históricos completos.
