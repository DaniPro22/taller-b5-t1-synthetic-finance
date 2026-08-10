# Protocolo común de experimentos individuales

## Objetivo

Este protocolo empieza después del freeze `v0.1.0-common-base`. Su objetivo es que los cuatro slots avanzados y `baseline_simple` sean comparables sin que cada integrante reimplemente datos, splits, constraints o downstream.

El problema común es generar trayectorias `civil_daily` para las 15 variables macro y diez fundamentales de baja frecuencia, condicionadas por tres retornos reales de mercado, y medir si sustituir parte del entrenamiento real por trayectorias sintéticas modifica la utilidad financiera downstream.

## Qué permanece común

Todos los experimentos reutilizan sin cambios:

- contrato generativo 2.0.1: `[B,T,28] -> [S,B,T,25]`;
- orden de features y hashes contractuales;
- train/validation/test y embargo;
- transforms, masks, staleness y constraints;
- `causal_nowcast` para cualquier uso downstream;
- los tres retornos de mercado como conditioning-only;
- el mismo downstream y las mismas métricas por tarea;
- test `sealed_not_evaluated` hasta autorización conjunta final.

`bridge_reconstruction` puede usarse para diagnóstico retrospectivo del generador, pero nunca para producir el dataset que entra al downstream.

## Grid común real/sintético

Para la comparación principal se usa el mismo grid para todos los generadores:

| Dataset | Real | Sintético |
|---|---:|---:|
| Control | 100 % | 0 % |
| Mix 25 | 75 % | 25 % |
| Mix 50 | 50 % | 50 % |
| Mix 75 | 25 % | 75 % |

Un dataset 100 % sintético puede añadirse como análisis exploratorio si el equipo llega con tiempo, pero no sustituye el grid común.

La cardinalidad total de entrenamiento debe mantenerse constante entre Control, Mix 25, Mix 50 y Mix 75. Validation permanece 100 % real. El test no se usa para elegir arquitectura, hiperparámetros, ratio ni seed.

## Responsabilidad individual por slot

Cada integrante implementa únicamente su arquitectura dentro de `generator_a`, `generator_b`, `generator_c` o `generator_d` y debe producir:

1. configuración y código de entrenamiento reproducible;
2. `TrainingResult` y curvas train/validation de loss;
3. checkpoint compatible con contrato 2.0.1;
4. generación `causal_nowcast` con seeds y `sample_id` trazables;
5. muestras raw y postprocesadas por la capa común;
6. resumen de estabilidad, warnings, recursos y tiempo de entrenamiento;
7. los artefactos necesarios para que la integración común pueda construir los cuatro mixes.

No se permite implementar transforms, constraints, mezcla o downstream alternativos dentro del slot.

## Integración común

La Fase 13 toma las salidas normalizadas de `baseline_simple` y de los cuatro slots y, con un único pipeline común:

1. construye Control/Mix 25/Mix 50/Mix 75;
2. entrena la misma arquitectura downstream para cada dataset dentro de cada tarea;
3. evalúa siempre sobre validation real;
4. genera la tabla comparativa y las figuras finales;
5. solo después de congelar decisiones puede autorizarse una evaluación final del test.

Las dos tareas downstream comunes son RV20 y retorno acumulado a 20 sesiones. Para la exposición de cinco minutos el equipo puede priorizar la tarea con la historia económica más clara, pero el código debe conservar la reproducibilidad de ambas si se reportan.

## Datos compartidos

Los datasets procesados completos no se versionan en Git. Antes de entrenar, los cuatro integrantes deben recibir el mismo bundle privado de datos comunes y verificar sus SHA-256. Como mínimo, el bundle de trabajo debe proporcionar los artefactos train/validation necesarios para:

- panel transformado y transform state;
- ventanas generativas civiles;
- macro nativa;
- fundamentales nativos;
- manifests asociados necesarios para lineage.

No se comparte `.env`, cachés, checkpoints de otro integrante ni artefactos financieros de test. Si dos integrantes no pueden demostrar que parten del mismo bundle/hash, sus resultados no son directamente comparables.

## Evidencia mínima para la entrega

Por cada modelo generativo, incluido `baseline_simple`, la integración final debe poder reconstruir:

- arquitectura y justificación;
- curva de loss y evidencia de convergencia;
- dataset sintético generado;
- resultados para los ratios comunes;
- tablas y gráficas comparables;
- configuración, seeds y hashes suficientes para reproducir el run.

El README final y el PDF se construyen a partir de estos resultados, no de la historia de PRs de la base común.
