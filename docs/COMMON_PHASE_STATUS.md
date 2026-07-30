# Estado de la fase común

- Fecha de actualización: 2026-07-30
- Rama: `feature/common-fundamentals`
- Base: `d6daace35e49e320163f9be90e33bc32e9fe183a`
- PR de Fase 4: pendiente de apertura

## Fases

| Fase | Estado |
|---|---|
| 0–2 | Terminadas y fusionadas |
| 3 — Macro | Cerrada y fusionada mediante PR #5 |
| 4 — Fundamentales | Técnicamente certificada; pendiente de PR, CI y merge |
| 5 — Mercado y targets | No iniciada |

No se ha implementado ningún modelo generativo avanzado.

## Fase 4 certificada

- Registry fundamental `1.0.0` congelado.
- 6 Energy: CVX, DVN, OXY, CTRA, OKE y HAL.
- 6 Utilities: CNP, D, PEG, AEE, EIX y AEP.
- NOV y HP excluidas por ausencia de test; PCG por ausencia de validation.
- Ranking original exclusivamente train; splits posteriores usados solo como
  gate de viabilidad empresarial.
- Diez columnas quarterly aprobadas; liabilities y free cash flow excluidas.
- Fuente SEC: 3.533 × 137, allowlist 95, `ELIGIBLE_WITH_WARNINGS` sin errores
  y `CERTIFIED`.
- Energy: 3.456 × 30.
- Utilities: 3.531 × 30.
- Quality: `CERTIFIED`; 36 amendments, 1 restatement, 0 unreliable, 0
  duplicados, 0 imputaciones, 0 interpolaciones y 0 filas diarias.
- Muestra: 120 filas públicas.
- Bundle local ignorado preparado con hashes.
- Fuente SEC intacta.

## Limitaciones declaradas

- Universo fijo de investigación; posible sesgo de supervivencia.
- Missing de long-term debt y otras combinaciones se conserva como gaps y
  futura máscara.
- Capex conserva el signo fuente, incluidos cuatro valores negativos en el
  subconjunto.
- Los datos permanecen en frecuencia de filing.
- No existe panel diario ni panel as-of.
- No se integró macro, mercado ni targets.

## Validación

- `python -m pytest`: 84 passed.
- `ruff check .`: passed.
- `python -m synthfinance.cli build-fundamentals-pilot`: `CERTIFIED`.
- Controles finales y SHA de commits: se completan antes del push.

## Próxima acción

Abrir y revisar la PR de Fase 4 contra develop. Tras CI verde y merge, iniciar
la Fase 5 de precios de mercado y targets.
