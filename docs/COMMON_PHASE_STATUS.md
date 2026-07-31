# Estado de la fase común

- Fecha: 2026-07-31
- Rama: `feature/common-original-panel`
- Base: `develop@6053a30f928d8d9bf51601b02a8c8dd604ac2219`
- Fase 6: técnicamente certificada; pendiente de PR, CI y merge

## Fases

| Fase | Estado |
|---|---|
| 0–5 | Terminadas y fusionadas en `develop` |
| 6 — Panel original as-of | Certificada en rama; pendiente de PR |
| 7 — Splits, transformaciones, ventanas y benchmark | No iniciada |

## Certificación de Fase 6

- Panel principal wide: 48.468 filas × 395 columnas.
- Cardinalidad: 12 tickers × 4.039 sesiones; cero claves duplicadas.
- Targets: 47.748 válidos y 720 inválidos conservados y marcados.
- Macro: 15 series; global más bloque sectorial aplicable, sin cruces Energy/Utilities.
- Fundamentales: 10 features por ticker/CIK, unidos as-of con selección en dos niveles.
- Cero violaciones PIT, contaminación sectorial, staleness negativa, imputación,
  interpolación, transformaciones, ventanas o generación sintética.
- Niveles de mercado: `trace_only`; targets: `label`; ambos no entrenables.
- Outputs completos, quality, manifest y diccionario locales e ignorados.
- Muestra pública versionable: 24 filas.

## Warnings explícitos

- Macro usa `release_aware_latest_vintage`, no vintages históricos PIT estrictos.
- Algunos fundamentales permanecen conocidos durante periodos largos; se conserva
  el valor con `staleness_calendar_days` y máscara, sin imputar ni ocultar el gap.
- La certificación de rama aún requiere CI y merge mediante PR.

## Próxima acción

Abrir y revisar la PR de Fase 6 contra `develop`. Tras CI verde y merge, iniciar
únicamente la Fase 7 de splits, transformaciones train-only, ventanas, máscaras y
benchmark con verdad diaria.
