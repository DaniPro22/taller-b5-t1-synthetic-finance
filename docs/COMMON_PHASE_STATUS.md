# Estado de la fase común

- Fecha: 2026-08-08
- Rama: `feature/common-baseline`
- Base: `develop@3f0a54f7091c78822c39878e7f2dbc61ffe1516e`
- PR #11: fusionada; Fase 9 cerrada
- Contrato generativo vigente: `2.0.0`, sin cambios
- Fase 10: técnicamente certificada y pendiente de PR
- Fase 11: no iniciada

## Resultado de Fase 10

- ADR 0008 `Accepted` y política civil congelada en 365 días, stride 28.
- Índice civil: 2.040 ventanas (`train=1.260`, `validation=312`, `test=468`).
- El índice XNYS anterior de 252 sesiones se conserva sin cambios y por hash.
- Entrada `[B,365,28]`; salida raw/final `[S,B,365,25]`.
- Los tres retornos son conditioning causal, nunca outputs ni variables proyectadas.
- Calibración estructural realizada con eventos oficiales deduplicados de train.
- Validation únicamente selecciona el multiplicador de ruido de la rejilla congelada.
- La auditoría de borde amplió una sola vez la rejilla hasta 4.0; validation
  seleccionó 4.0 y el manifest conserva un warning de óptimo en el borde.
- La auditoría final usa NLL gaussiana completa y propaga la escala diaria con
  `sqrt(horizon_calendar_days)`; conserva los 2.269 diagnósticos de eventos.
- La cola NLL está dominada por shocks fundamentales SEC de validation, no por
  unidades USD: los residuos están en espacio model-ready y no se aplica clipping.
- Dos construcciones consecutivas del índice civil produjeron el mismo contenido
  y `semantic_content_hash=cc9ebedc…6389`; el SHA binario secundario fue también
  idéntico (`4f45bab6…d13c`) en el entorno local.
- `utilities_value_added_share_gdp` no es constante: 35 eventos train, cinco
  valores exactos y rango 0.4; se corrigió el fallback de MAD cero.
- Bridge y causal tienen outputs separados; solo causal train queda preparado para mezclas.
- La inversión y la proyección se ejecutan en la capa común de Fase 8.
- Checkpoint NumPy portable (`parameters.npz`, sin pickle), seeds deterministas y save/load exacto.
- Outputs productivos y manifests permanecen locales e ignorados.

## Garantías

- `generator_a`, `generator_b`, `generator_c` y `generator_d` permanecen intactos.
- `baseline_simple` vive en un registry de referencia separado.
- No se accedió a test durante fit, no se usaron anchors futuros en causal y bridge está bloqueado para downstream.
- No se entrenó ni implementó ningún modelo avanzado.

## Próxima acción

Abrir y revisar la PR de Fase 10 contra `develop`. Tras CI verde y merge,
revisar y autorizar expresamente la Fase 11.
