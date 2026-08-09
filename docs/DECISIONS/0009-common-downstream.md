# ADR 0009 — Downstream financiero común

- Estado: Accepted
- Fecha: 2026-08-08

## Contexto

La utilidad financiera de las representaciones originales y sintéticas debe medirse con un
downstream único, seleccionado antes de observar cualquier resultado generativo o el test. Los
targets RV20 y retorno total futuro a 20 sesiones ya están certificados, y la Fase 7 congeló las
ventanas causales de 60 sesiones.

## Decisión

- Se usan dos tareas de regresión independientes: RV20 y retorno total futuro a 20 sesiones.
- RV20 se entrena como `log(max(RV20, 1e-8))`, estandarizado con train. El retorno conserva signo y
  se estandariza con train. Ambos transforms son invertibles y persistidos.
- El conjunto común contiene exactamente `train_mean`, Ridge NumPy con alpha
  `{0.01, 0.1, 1, 10}` y una TCN causal pequeña con dos bloques residuales, kernel 3,
  dilations `[1,2]`, dropout 0.1 y la rejilla aprobada.
- Cada tarea selecciona independientemente con datos originales train/validation, tres seeds y
  media por ticker con igual peso. Los empates dentro del 1 % favorecen menos parámetros, menor
  dispersión y después `candidate_id` lexicográfico.
- PyTorch `2.7.1` es exclusivamente el extra `downstream`, CPU y determinista; no es dependencia
  del contrato generativo ni del paquete mínimo.
- El schema downstream contiene 28 valores model-ready, contextos certificados y 25 canales
  `generated_mask`; targets, precios en nivel y metadata nunca son features.
- Los datos sintéticos solo pueden entrar mediante `causal_nowcast`; bridge se rechaza. Se
  sustituyen únicamente las 25 variables macro/fundamentales y se conservan los tres retornos.
- Test queda sellado: `test_status=sealed_not_evaluated`. En Fase 11 solo se permite metadata
  estructural congelada. Ningún valor, label, predicción, métrica o decisión puede usar test.

## Roles de evaluación

La selección predictiva real-only identifica `train_mean` como ganador global de validation en
ambas tareas. Es un control incondicional válido, pero no consume features y por ello no puede
medir por sí solo la utilidad de sustituir una representación macro/fundamental. Se congelan dos
roles distintos:

| Tarea | `predictive_control` | `synthetic_utility_probe` |
|---|---|---|
| Volatilidad | `train_mean` | `causal_tcn_small_c16_lr0.001` |
| Retorno | `train_mean` | `causal_tcn_small_c32_lr0.0003` |

Los probes son las mejores TCN feature-dependent de su tarea según validation real-only y quedan
fijadas antes de comparar datos sintéticos. No son ganadoras globales. Ridge queda fuera como probe
principal por su inestabilidad out-of-time documentada.

La Fase 12 reutilizará exactamente la misma arquitectura, pesos/protocolo y seeds sobre tres
representaciones derivadas por nombre del schema: `market_only`,
`original_macro_fundamentals` y `synthetic_macro_fundamentals`. Los tres retornos, targets,
fechas y estáticas permanecen idénticos; únicamente el último caso sustituye los 25 canales
macro/fundamentales y activa su `generated_mask`.

Para una métrica donde menor es mejor se congelan:

```text
utility_delta = metric(synthetic) - metric(original)
utility_improvement = metric(original) - metric(synthetic)
original_information_delta = metric(original) - metric(market_only)
```

Estos deltas no se calculan aún con datasets sintéticos completos. El sanity real-only solo
comprueba que los probes reaccionan al bloque sustituible. Se añade además
`volatility_persistence`, benchmark causal no entrenable construido con los últimos 20 retornos
propios disponibles hasta el endpoint; no es un utility probe ni amplía la rejilla.

Interpretaciones futuras:

1. el sintético mejora el probe y supera los controles;
2. mejora el probe frente a original, pero no supera `train_mean`;
3. produce un efecto esencialmente nulo;
4. degrada la utilidad predictiva.

Mejorar el probe no implica necesariamente superar el control incondicional.

## Acceso por split

Todo lector requiere `allowed_splits`; el default es `[train, validation]`. PyArrow Dataset aplica
el predicado antes de materializar filas. Un guard central valida petición, contenido materializado,
fit, selección, evaluación y escritura. `authorized_test_evaluation` queda deshabilitado.

La lectura estructural previa a la implementación se registra como:

```text
metadata_only_access = true
test_value_access = false
test_label_access = false
test_decision_influence = false
```

## Consecuencias

- La arquitectura no favorece a ningún generador porque se congela usando solo datos originales.
- Validation participa en selección y early stopping; nunca se reentrena sobre train+validation.
- Las 720 filas con target inválido permanecen upstream, pero nunca son endpoints downstream.
- La primera evaluación oficial de test se difiere a Fase 13/14.
- Fase 12 podrá construir mezclas sin modificar este downstream ni sus hiperparámetros.
- La comparación de utilidad debe informar siempre control predictivo, probe y feature set; nunca
  presentar la TCN fijada como ganadora global.

## Alternativas rechazadas

- Seleccionar observando outputs sintéticos o test.
- Compartir una configuración elegida solo por RV20 con la tarea de retorno.
- Usar bridge para downstream causal.
- Convertir PyTorch en dependencia principal.
- Colapsar `sample_id` o generar retornos de mercado.
