# ADR 0003 — Realineación del alcance macro común

- Estado: **Proposed**
- Fecha: 2026-07-29
- Decisores: responsable de la base común y equipo B5-T1
- Contrato de referencia: `AGENTS.md`, secciones 3 y 6
- Relación: realinea la Fase 3 y, si se acepta, sustituye el alcance operativo
  provisional de la ADR 0002 sin reescribir su contexto histórico

## Contexto

La primera implementación de la Fase 3 intentó reconstruir un panel completo de
vintages históricos ALFRED. Durante la validación live se comprobó que el
cliente interpretaba `output_type=2` y `output_type=3` como si devolvieran el
esquema fila de `output_type=1`. La corrección técnica ya preservada:

- valida los códigos con `fred/series`;
- pagina `fred/series/vintagedates`;
- interpreta claves dinámicas de vintage;
- obtiene primeras publicaciones con `output_type=4`;
- reconstruye revisiones y `previous_value`;
- aplica disponibilidad conservadora y controles anti-leakage.

Esta capacidad es útil para un modo estricto y para trabajo futuro del TFM,
pero no debe bloquear el taller. Además, cuatro códigos Energy configurados
como FRED no existen en ese servicio:

- `WCESTUS1`;
- `WCRFPUS2`;
- `WPULEUS3`;
- `WGTSTUS1`.

Los cuatro conceptos pueden tener representación en EIA, pero no pueden
sustituirse ni activarse sin aprobar primero su ruta, facets, unidad y
semántica. Mantener el PIT ALFRED completo como requisito central impide
seleccionar fuentes oficiales adecuadas para Energy y Utilities y excede la
necesidad operativa del taller.

## Decisión propuesta

1. El modo obligatorio del taller será
   `release_aware_latest_vintage`.
2. Este modo consumirá la historia oficial disponible en el snapshot, conservará
   la fecha de referencia y utilizará la mejor evidencia de publicación
   defendible: timestamp, fecha, calendario oficial o lag conservador aprobado.
3. Toda observación declarará `vintage_policy`, precisión de disponibilidad,
   método y limitaciones. Latest-vintage no se presentará como PIT estricto.
4. `strict_historical_vintages` se conservará como extensión futura opcional.
   La corrección FRED/ALFRED seguirá desacoplada y no será un gate del taller.
5. FRED/ALFRED no será la única fuente. Energy y Utilities podrán usar EIA,
   BEA, BLS, Federal Reserve u otra fuente oficial aprobada.
6. Se producirán tres datasets canónicos en frecuencia nativa:
   - macro global;
   - macro Energy;
   - macro Utilities.
7. La Fase 3 no rellenará, interpolará ni generará frecuencia diaria.
8. La generación diaria corresponderá primero al método simple compartido y,
   después del freeze, a los modelos individuales.
9. Macro y fundamentales no se integrarán durante la ingesta. Solo se unirán al
   construir el panel original de decisión y los datasets downstream.
10. Antes de modificar `configs/data/macro_mvp.yaml` o el pipeline productivo,
    se aprobarán exactamente 15 variables, con fuente, frecuencia, unidad,
    disponibilidad y regla de agregación.

## Consecuencias

### Positivas

- La Fase 3 resulta viable y reproducible con fuentes apropiadas para cada
  grupo.
- Los cuatro integrantes recibirán las mismas 15 variables y snapshots.
- El rigor ALFRED ya implementado se conserva para el TFM y para análisis
  futuros.
- Los datasets nativos no se confunden con trayectorias diarias generadas.
- Las limitaciones de disponibilidad quedan explícitas y auditables.

### Costes y limitaciones

- `release_aware_latest_vintage` tiene menor rigor histórico que un panel de
  primeras publicaciones y revisiones.
- Los valores latest-vintage pueden incorporar revisiones que no eran conocidas
  en fechas pasadas.
- Esta limitación deberá declararse en manifests, metodología y resultados.
- Será necesario diseñar y probar adapters oficiales adicionales, especialmente
  para EIA.
- La Fase 3 no puede continuar hasta aprobar exactamente las 15 variables.

## Alternativas rechazadas

1. **Bloquear la Fase 3 hasta completar ALFRED PIT.** Excede el alcance del
   taller y no resuelve las fuentes sectoriales.
2. **Eliminar el cliente ALFRED corregido.** Perdería una capacidad validada y
   útil para el TFM.
3. **Permitir que cada integrante descargue sus variables.** Rompería la
   comparabilidad experimental.
4. **Usar códigos sustitutos sin ADR.** Cambiaría el significado económico de
   forma no auditable.

## Condición de aceptación

Esta ADR solo podrá pasar a **Accepted** cuando:

1. el responsable dé aprobación humana explícita a la realineación; y
2. se apruebe posteriormente la lista definitiva de exactamente 15 variables
   globales, Energy y Utilities.

Hasta entonces:

- no se modifica `configs/data/macro_mvp.yaml`;
- no se implementan nuevas descargas productivas;
- no se generan datasets macro diarios;
- no se inicia la Fase 4.
