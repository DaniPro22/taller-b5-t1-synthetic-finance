# Estado de la fase común

- Fecha de actualización: 2026-07-29
- Rama: `feature/common-macro-mvp`
- HEAD antes de la tarea: `0246ee4618513a10ffb8e800c5d6602229d1a166`
- HEAD tras preservar la corrección técnica:
  `9f0828c7b21409666e4db39a93d4e738e0ac29ca`
- HEAD al finalizar: el commit local
  `docs: realign common macro phase with workshop scope` que contiene este
  documento. Su SHA se obtiene con `git rev-parse HEAD` y se comunica en la
  entrega de la tarea; no se incluye dentro del propio commit para evitar una
  autorreferencia imposible.
- PR abierta para esta rama: ninguna

## Fases

| Fase | Estado | Evidencia |
|---|---|---|
| 0 — Descubrimiento | Terminada y fusionada en `develop` | ADR 0001 e inventario SEC |
| 1 — Scaffold | Terminada y fusionada en `develop` | entorno, CLI, CI y configuración |
| 2 — Contratos y calendarios | Terminada y fusionada en `develop` | schemas, calendarios, PIT, splits y tests |
| 3 — Macro | En realineación | ADR 0003 propuesta; lista de 15 sin aprobar |
| 4 — Fundamentales | No iniciada | expresamente fuera del alcance actual |

No se ha implementado ningún modelo generativo avanzado.

## Commits locales creados en esta tarea

1. `9f0828c7b21409666e4db39a93d4e738e0ac29ca` —
   `fix: support ALFRED vintage schemas and robust live ingestion`.
2. `docs: realign common macro phase with workshop scope` — commit que
   contiene la ADR y los documentos de continuidad; su SHA se comunica al
   finalizar.

## Resultado de la validación live

La clave FRED fue detectada sin mostrarla. La corrección ALFRED quedó
preservada y validada mediante tests y consultas live controladas.

Series FRED técnicamente válidas:

- `ICSA`;
- `CPILFESL`;
- `INDPRO`;
- `TCU`;
- `PAYEMS`;
- `GDPC1`.

Códigos rechazados por `fred/series` como inexistentes:

- `WCESTUS1`;
- `WCRFPUS2`;
- `WPULEUS3`;
- `WGTSTUS1`.

La validación completa en memoria produjo datos canónicos para seis series y
confirmó:

- interpretación de claves dinámicas de `output_type=2`;
- publicaciones iniciales mediante `output_type=4`;
- revisiones y `previous_value`;
- `available_at_ts` al final del día de Nueva York;
- cero duplicados lógicos;
- ninguna sustitución retroactiva;
- ninguna serie bloqueada incorporada.

El código corregido se conserva como soporte de
`strict_historical_vintages`. No es requisito bloqueante del taller.

## Outputs y datos

- Outputs macro persistidos: **ninguno**.
- Snapshots macro: **ninguno**.
- Manifests macro: **ninguno**.
- Respuestas raw: **ninguna**.
- Datos nuevos descargados: **ninguno**.
- Datos SEC modificados: **ninguno**.

## Decisiones pendientes

1. Aprobar o rechazar la ADR 0003.
2. Seleccionar exactamente 15 variables.
3. Aprobar la distribución global, Energy y Utilities.
4. Aprobar fuente, código/endpoint, frecuencia, unidad, disponibilidad y regla
   de agregación de cada variable.
5. Definir los tres outputs macro nativos antes de adaptar el pipeline.

## Próxima acción exacta

Revisar y aprobar la ADR de realineación y seleccionar exactamente las 15
variables macro globales, Energy y Utilities antes de modificar la
configuración o el pipeline productivo.

## Estado de entrega de esta sesión

- Working tree: limpio tras los dos commits locales.
- Push: pendiente y no autorizado.
- PR: pendiente y no autorizada.
- Merge: pendiente y no autorizado.
- Fase 4: no iniciada.
