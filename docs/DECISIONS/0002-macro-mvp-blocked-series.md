# ADR 0002 — Fuentes bloqueadas del Macro MVP

- Estado: **Proposed**
- Fecha: 2026-07-29
- Decisores: responsable de la base común y equipo B5-T1
- Contrato de referencia: `AGENTS.md`, sección 9.1

## Contexto

El Macro MVP exige 18 conceptos de baja frecuencia y prohíbe reemplazar una
serie silenciosamente cuando no existe metadata point-in-time suficiente.
Para uso causal no basta conocer el periodo económico: debe demostrarse cuándo
cada publicación y revisión estuvo disponible.

La revisión de las interfaces oficiales permite habilitar diez series mediante
vintages ALFRED. Ocho conceptos requieren una decisión científica o una fuente
de historial de publicación adicional.

## Decisión provisional

Mantener las 18 entradas en `configs/data/macro_mvp.yaml`, pero bloquear las
siguientes ocho:

| Serie | Motivo | Decisión necesaria |
|---|---|---|
| `working_natural_gas_storage` | La respuesta de datos EIA seleccionada no aporta timestamps históricos de publicación. | Obtener calendario histórico verificable o aprobar una fuente PIT alternativa. |
| `oil_gas_rig_count` | El archivo de Baker Hughes no expone un timestamp histórico machine-readable por observación. | Aprobar método y evidencia para reconstruir releases. |
| `energy_ppi` | `PPIDES` es candidato, pero fija un concepto económico concreto. | Aprobar código, ajuste estacional y unidad. |
| `retail_sales` | `RSAFS` y `RSXFS` tienen alcances económicos diferentes. | Elegir explícitamente uno. |
| `natural_gas_production` | El dato mensual EIA no demuestra en la misma interfaz cuándo se publicó cada vintage. | Aportar historial de releases o proxy aprobado. |
| `retail_electricity_sales` | Mismo bloqueo de disponibilidad histórica EIA. | Aportar historial de releases o proxy aprobado. |
| `average_retail_electricity_price` | Mismo bloqueo de disponibilidad histórica EIA. | Aportar historial de releases o proxy aprobado. |
| `energy_utilities_value_added` | Falta congelar la agregación BEA exacta y su calendario histórico de releases. | Aprobar industrias, tabla, línea y vintages. |

No se aplicarán lags fijos inferidos, scraping no auditado ni sustituciones por
series de alcance diferente. Los adaptadores EIA rechazan filas que no
contengan `release_at_ts`.

## Consecuencias

### Positivas

- El pipeline no presenta como PIT un dato cuya disponibilidad no puede probar.
- El registro completo sigue mostrando los huecos del diseño aprobado.
- Las diez series habilitadas permiten probar de extremo a extremo el contrato
  canónico y el estado diario.

### Costes

- El Macro MVP queda operativo con advertencias, no completo, hasta resolver
  las ocho decisiones.
- Cualquier experimento que necesite las 18 series deberá esperar la aprobación
  y una nueva versión del registro.

## Criterio de aceptación

Esta ADR puede pasar a **Accepted** cuando el responsable apruebe expresamente
cada código/proxy o acepte mantener la correspondiente serie fuera del
experimento común. Toda activación exige tests de disponibilidad, revisión y
actualización del hash del registro.
