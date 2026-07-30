# Estado de la fase común

- Fecha de actualización: 2026-07-30
- Rama: `feature/common-macro-mvp`
- HEAD antes de la tarea: `0246ee4618513a10ffb8e800c5d6602229d1a166`
- HEAD tras preservar la corrección técnica:
  `9f0828c7b21409666e4db39a93d4e738e0ac29ca`
- HEAD publicado antes de esta auditoría:
  `85a62d5e5018c4ac6f7903b5b2dc28762b9d94ef`.
- HEAD al finalizar: el commit documental de validación EIA que contiene este
  documento. Su SHA se comunica en la entrega y no se autorreferencia aquí.
- PR abierta para esta rama: ninguna

## Fases

| Fase | Estado | Evidencia |
|---|---|---|
| 0 — Descubrimiento | Terminada y fusionada en `develop` | ADR 0001 e inventario SEC |
| 1 — Scaffold | Terminada y fusionada en `develop` | entorno, CLI, CI y configuración |
| 2 — Contratos y calendarios | Terminada y fusionada en `develop` | schemas, calendarios, PIT, splits y tests |
| 3 — Macro | En selección final | ADR 0003 propuesta; propuesta 5/5/5 validada y sin congelar |
| 4 — Fundamentales | No iniciada | expresamente fuera del alcance actual |

No se ha implementado ningún modelo generativo avanzado.

## Publicación

- La rama se publicó sin `force` en
  `origin/feature/common-macro-mvp`.
- El SHA remoto al iniciar esta tarea fue
  `85a62d5e5018c4ac6f7903b5b2dc28762b9d94ef`.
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

La clave EIA se detectó sin mostrarla. EIA API v2 validó metadata, facets,
unidades, cobertura y una muestra de diez filas para:

- E01–E06;
- U01, U02, U06 y U07.

Todas las muestras devolvieron HTTP 200, diez valores numéricos y cero nulos.
Hallazgos:

- E01 se corrige a `WCESTUS1` en EIA v2 y excluye SPR y lease stocks;
- E02 es el facet de serie `WCRFPUS2` dentro de `petroleum/sum/sndw`;
- E05 empieza el 2010-01-01;
- U06 aporta generación física mensual reproducible desde 2001;
- U07 empieza el 2019-01-01 y no cubre train.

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
6. Aprobar el tratamiento de los huecos iniciales de E05 y E08.
7. Aprobar la sustitución propuesta de U04 por U06.

## Próxima acción exacta

Revisar y aprobar o corregir la ADR 0003 y la propuesta definitiva de 15
variables macro validada con FRED y EIA. Solo después se podrá modificar
`macro_mvp.yaml` e implementar la descarga histórica completa.

## Estado de entrega de esta sesión

- Working tree: debe quedar limpio tras el commit documental.
- Push: rama publicada; la validación documental se publica al finalizar.
- PR: no abierta.
- Merge: pendiente y no autorizado.
- ADR 0003: `Proposed`.
- Propuesta de 15 variables: no congelada.
- `configs/data/macro_mvp.yaml`: sin modificar.
- Históricos completos: no descargados.
- Fase 4: no iniciada.
