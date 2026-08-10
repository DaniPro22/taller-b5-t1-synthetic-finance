# ADR 0007 — Interfaz generativa común

- Estado: **Accepted**
- Fecha: 2026-08-08
- Decisores: responsable de la base común y equipo B5-T1
- Contrato de referencia: `AGENTS.md`, Fase 9

## Contexto

Las Fases 7 y 8 congelaron representación model-ready, ventanas, máscaras y
constraints, pero todavía no existe una frontera única para los cuatro futuros
generadores. Permitir que cada implementación materialice datos, reordene
features, derive seeds o serialice checkpoints por su cuenta rompería la
comparabilidad.

El panel productivo de Fase 7 está alineado a XNYS. El contrato debe soportar
además `civil_daily` para trayectorias latentes macro y fundamentales, aunque su
artifact productivo completo todavía no existe. Fase 9 congela ese contrato y
sus fixtures sin inventar datos ni reabrir Fase 7.

## Decisión

1. La interfaz es agnóstica al framework y depende solo de tipos estándar,
   NumPy, dataclasses/Pydantic y paths portables.
2. Los cuatro IDs son `generator_a`, `generator_b`, `generator_c` y
   `generator_d`; permanecen neutrales y en estado `stub`.
3. `WindowBatch` usa ejes `[B,T,F_input]`; `RawGeneratedBatch` y
   `GeneratedBatch` usan `[S,B,T,F_generated]`. Los valores model-ready son `float32`, las unidades
   originales proyectadas son `float64` y las máscaras/flags son `int8`.
4. `F_input=28`: 25 macro/fundamentales más tres retornos de mercado causales.
   `F_generated=25`: solo 15 macro y diez fundamentales. Los retornos propios,
   sectoriales y SPY son conditioning-only, nunca output sintético ni objeto de
   constraints económicos. Ambos órdenes se congelan con hashes distintos.
5. El materializador común consume panel e índices de Fase 7 e interpreta
   `source_row` con su orden canónico estable `(ticker, decision_date)`; no
   imputa, interpola ni reconstruye ventanas por su cuenta.
6. Cada batch declara exactamente un calendario (`civil_daily` o `XNYS`) y un
   modo (`causal_nowcast` o `bridge_reconstruction`). Ambos forman parte de
   hashes y lineage.
7. Causal rechaza anchors futuros y es el único modo downstream. Bridge queda
   limitado a reconstrucción retrospectiva.
8. La salida canónica son muestras raw. Los cuantiles se derivarán en Fase 13.
   Los modelos no aplican transformaciones inversas ni constraints: una capa
   común produce `GeneratedBatch` con raw y projected claramente separados.
9. `BaseSyntheticGenerator` fija `fit`, `sample_raw`, `save`, `load`,
   capabilities y versión. No incluye métricas ni evaluación financiera.
10. Seeds se derivan por SHA-256 estable desde base seed, generator, run, split,
    window y sample; `hash()` de Python está prohibido.
11. Los checkpoints usan un manifest JSON común y un payload seguro del
    framework. Pickle arbitrario no es contrato válido; PyTorch futuro usará
    `state_dict`, no el objeto completo.
12. Los runs viven bajo
    `artifacts/runs/<run_id>/models/<generator_id>/`; todas las rutas guardadas
    son relativas y cualquier traversal o escritura exterior se rechaza.
13. Generación y evaluación permanecen separadas. Métricas, gráficos y
    comparación corresponden a Fase 13.

## Consecuencias

- Los cuatro integrantes reciben shapes, orden, seeds, paths y lineage
  idénticos sin imponerles un framework.
- La CI común permanece CPU-only y sin dependencias de deep learning.
- Los stubs importan y fallan de manera informativa, sin crear checkpoints ni
  muestras.
- Fase 10 podrá implementar el método simple contra la misma frontera.
- La materialización productiva `civil_daily` sigue pendiente y queda declarada,
  no simulada silenciosamente.

## Alternativas rechazadas

- Promover PyTorch a dependencia obligatoria.
- Exigir cuantiles como salida directa del modelo.
- Permitir save/load mediante pickle arbitrario.
- Crear contratos distintos por arquitectura o framework.
- Dejar seeds, feature order o materialización a cada implementación.
- Añadir `evaluate` con métricas que todavía no están congeladas.

## Condición de aceptación

La ADR queda **Accepted** tras certificar materialización, schemas, registry,
stubs, seeds, checkpoints y smoke tests sin modificar las decisiones aceptadas
de Fases 7–8.

## Corrección contractual previa a PR

La auditoría previa a la PR detectó que la primera implementación exigía
erróneamente `F_output == F_input == 28`. La corrección cambia campos públicos,
shapes y hashes; por tanto, el contrato se incrementa de `1.0.0` a `2.0.0`.

La versión 2.0.0 declara `input_feature_names`,
`conditioning_feature_names`, `generated_feature_names`, hashes separados e
índices de generación. La rejilla de salida generada es `civil_daily`. Los tres
retornos proceden de XNYS y solo pueden entrar al conditioning civil mediante
alineación as-of hacia atrás, manteniendo `observed_mask=0` en fines de semana
y festivos para no inventar nuevos retornos.

## Nota de supersesión 2.0.1

La remediación pre-release aprobada el 2026-08-10 clasifica esa última
semántica como cambio productivo observable y la supersede de forma limitada.
El contrato 2.0.1 alinea cada retorno desde su última observación válida:
`conditioning_observed_mask=1` indica contexto válido conocido y
`market_new_observation_flag=1` indica una observación válida recibida en la
fecha civil. Missing no avanza el contexto; antes de la primera observación,
valor neutral y ambas señales permanecen a cero.

No cambian shapes, feature order ni feature schema hashes. La reconciliación
y su frontera de gobierno se registran en [ADR 0010](0010-common-base-boundary.md).
Los checkpoints 2.0.0 son incompatibles con runtime 2.0.1.
