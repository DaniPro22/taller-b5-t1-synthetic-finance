# Estado de la fase común

- Fecha: 2026-07-31
- Rama: `feature/common-benchmark`
- Base: `develop@209eba034c358ee014063b4a2d1bc353ab7a41ee`
- PR #8: fusionada; Fase 6 cerrada
- Fase 7: técnicamente certificada; pendiente de PR, CI y merge

## Fases

| Fase | Estado |
|---|---|
| 0–6 | Terminadas y fusionadas en `develop` |
| 7 — Transformaciones, ventanas, máscaras y benchmark | Certificada en rama; pendiente de PR |
| 8 — Constraints e interfaz de generadores | No iniciada |

## Certificación de Fase 7

- Panel transformado: 48.468 filas × 145 columnas; conserva los 720 labels
  inválidos y excluye niveles de precios y targets de los inputs entrenables.
- 28 valores transformados: 15 macro, 10 fundamentales y 3 retornos de mercado.
- 138 scalers ajustados solo con train: 137 por IQR y un fallback constante
  (`CTRA × operating_cash_flow`, escala 1).
- Ventanas generativas: 1.968 (train 1.212, validation 300, test 456).
- Ventanas downstream: 45.144 (train 26.220, validation 7.896, test 11.028).
- Benchmark: 15 series, 59.985 verdades diarias y 179.955 filas por los tres
  esquemas; verdad e inputs enmascarados se guardan por separado.
- Cero cruces de split, violaciones de embargo, labels en features, niveles de
  precio entrenables o verdad oculta visible.
- Manifest de test congelado:
  `64b652e6316806e082fea737d6147cd915e4e9c68d07d20060b4c8737029fbc9`.
- Outputs completos, quality, manifests y estados locales e ignorados.

## Warnings explícitos

- La inversión numérica tiene error absoluto máximo `5,4931640625e-4` sobre
  importes fundamentales de gran escala; el round-trip relativo es estable.
- Un scaler fundamental de CTRA carece de dispersión en train y usa escala 1,
  marcado como `constant_feature=true`.
- Macro mantiene la limitación `release_aware_latest_vintage` documentada.

## Próxima acción

Abrir y revisar la PR de Fase 7 contra `develop`. Tras CI verde y merge,
planificar la Fase 8 sin implementar todavía generadores avanzados.
