# Estado de la fase común

- Fecha: 2026-07-31
- Rama: `feature/common-market-targets`
- Base: `2a77b02696c68f43ad87c932a45bd1aa785b26a8`
- Fase 5: técnicamente certificada; pendiente de PR, CI y merge

## Fases

| Fase | Estado |
|---|---|
| 0–4 | Terminadas y fusionadas |
| 5 — Mercado y targets | Certificada en rama; pendiente de PR |
| 6 — Panel original as-of | No iniciada |

## Certificación de Fase 5

- ADR 0004 `Accepted`.
- Registry 1.0.0 congelado: 12 empresas y 3 benchmarks.
- Tiingo EOD: 60.585 filas, 4.039 por símbolo, cero gaps/duplicados.
- Calendario común XNYS/XNAS: 4.039 sesiones, cero diferencias y 34 cierres
  tempranos; decisión a cierre + 1 segundo.
- Targets solo para 12 empresas: 48.468 filas; 47.748 válidas y 720 inválidas.
- 972 filas de acciones corporativas; dividendos y splits preservados.
- `adjClose` es total return y `divCash` no se suma de nuevo.
- Outputs completos, quality y manifest locales e ignorados.
- Muestra versionable: 24 filas.
- No se integró macro ni fundamentales y no se inició Fase 6.

## Warning operativo

La ejecución completa fue correcta. Una repetición inmediata recibió HTTP 429
por el límite horario; no se forzó un bypass. La regeneración de quality se
hizo desde el snapshot completo ya descargado.

## Próxima acción

Abrir y revisar la PR de Fase 5 contra develop. Tras CI verde y merge, iniciar
la Fase 6 del panel original as-of.
