# Estado de la fase común

- Fecha de actualización: 2026-07-29
- Rama: `feature/common-macro-mvp`
- HEAD antes de la tarea: `0246ee4618513a10ffb8e800c5d6602229d1a166`
- HEAD tras preservar la corrección técnica:
  `9f0828c7b21409666e4db39a93d4e738e0ac29ca`
- HEAD publicado antes de esta auditoría:
  `ce678f9e54e5ec88ebeecc0aca3d22e748a3f389`.
- HEAD al finalizar: el commit documental de selección que contiene este
  documento. Su SHA se comunica en la entrega y no se autorreferencia aquí.
- PR abierta para esta rama: ninguna

## Fases

| Fase | Estado | Evidencia |
|---|---|---|
| 0 — Descubrimiento | Terminada y fusionada en `develop` | ADR 0001 e inventario SEC |
| 1 — Scaffold | Terminada y fusionada en `develop` | entorno, CLI, CI y configuración |
| 2 — Contratos y calendarios | Terminada y fusionada en `develop` | schemas, calendarios, PIT, splits y tests |
| 3 — Macro | En selección | ADR 0003 propuesta; propuesta 5/5/5 sin congelar |
| 4 — Fundamentales | No iniciada | expresamente fuera del alcance actual |

No se ha implementado ningún modelo generativo avanzado.

## Publicación

- La rama se publicó sin `force` en
  `origin/feature/common-macro-mvp`.
- El primer SHA remoto de esta tarea fue
  `ce678f9e54e5ec88ebeecc0aca3d22e748a3f389`.
- No se abrió PR y no se realizó merge.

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
6. Proporcionar una `EIA_API_KEY` por el mecanismo de secretos del proyecto
   para validar seis endpoints finalistas; no se modificó `.env`.

## Próxima acción exacta

Revisar y aprobar, corregir o rechazar la ADR 0003 y la propuesta exacta de 15
variables macro. Solo después se podrá congelar el registry y modificar
`configs/data/macro_mvp.yaml`.

## Estado de entrega de esta sesión

- Working tree: debe quedar limpio tras el commit documental.
- Push: rama publicada; commit documental se publica al finalizar.
- PR: no abierta.
- Merge: pendiente y no autorizado.
- ADR 0003: `Proposed`.
- Propuesta de 15 variables: no congelada.
- `configs/data/macro_mvp.yaml`: sin modificar.
- Históricos completos: no descargados.
- Fase 4: no iniciada.
