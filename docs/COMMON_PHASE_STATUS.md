# Estado de la fase común

- Fecha: 2026-08-08
- Rama: `feature/common-constraints`
- Base: `develop@24e54a60b68450cab1d777df494e34c95c610bc7`
- PR #9: fusionada; Fase 7 cerrada
- Fase 8: técnicamente certificada en rama; pendiente de PR, CI y merge

## Fases

| Fase | Estado |
|---|---|
| 0–7 | Terminadas y fusionadas en `develop` |
| 8 — Restricciones económicas y contables | Certificada en rama; pendiente de PR |
| 9 — Interfaces y modelos generativos | No iniciada |

## Certificación de Fase 8

- ADR 0006: `Accepted` tras mapping sin contradicciones.
- Registry: 15 macro + 10 fundamentales, 25/25 con política explícita.
- Proyección: unidades originales, `float64`, raw/projected, residuales, coste,
  tolerancia, warnings y lineage.
- Calendario: civil diario para endpoints, sumas y promedios.
- Modos: bridge retrospectivo bloqueado para downstream; causal rechaza anchors
  futuros.
- Contabilidad: liabilities no existe como feature; implied liabilities es solo
  diagnóstico no entrenable y no modifica assets/equity.
- Quince fixtures deterministas certificados; incompatibilidades y futuro se
  detectan como errores.
- Outputs: tres artefactos locales ignorados; ningún dataset sintético.
- Ningún modelo, interfaz generativa ni trabajo de Fase 9 iniciado.

## Próxima acción

Abrir y revisar la PR de Fase 8 contra `develop`. Tras CI verde y merge,
planificar la Fase 9 sin implementar modelos avanzados fuera del alcance que se
apruebe expresamente.
