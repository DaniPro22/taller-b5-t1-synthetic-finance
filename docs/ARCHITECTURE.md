# Arquitectura de la base común

## Estado actual

Las Fases 0–7 están fusionadas en `develop`. La Fase 8 está técnicamente
certificada en `feature/common-constraints` y pendiente de PR, CI y merge.

```text
macro native 5/5/5 ───────────┐
fundamentals native 6/6 × 10 ─┼─► panel original wide (48.468 × 395)
market prices + targets ──────┘                 │
                                               ├─► transform train-only (48.468 × 145)
                                               ├─► índices 252/20 y 60/1
market adjClose 12 + 3 ─────────────────────────└─► benchmark enmascarado
```

## Componentes vigentes

```text
configs/data/panel_original.yaml
configs/data/panel_transforms.yaml
configs/windows/common.yaml
configs/benchmark/masked_daily.yaml
configs/splits/default.yaml
        │
        └── data/
             ├── panel_registry.py / panel_pipeline.py
             ├── transformations.py
             ├── windows.py
             ├── masking.py
             └── benchmark_pipeline.py
```

## Frontera de fuentes

- SEC permanece read-only y no se consulta durante Fase 7.
- El transformador consume exclusivamente el panel y diccionario certificados
  de Fase 6, verificando el hash del panel.
- El benchmark consume exclusivamente el Parquet de mercado certificado de
  Fase 5 y verifica su manifest.
- Ningún componente llama a FRED, EIA, SEC o Tiingo durante estos builds.

## Flujo de transformación

1. El diccionario de Fase 6 autoriza roles de origen.
2. Macro y fundamentales se transforman según semántica congelada.
3. Los retornos se calculan dentro de ticker y split desde `adjClose`.
4. Scalers robustos se ajustan solo con train.
5. Missing se neutraliza a cero conservando `observed_mask`.
6. No aplicabilidad conserva `applicable_mask=0` y no se trata como missing.
7. Labels se copian sin transformar y no entran en el registro de inputs.

## Ventanas y embargo

El índice generativo usa 252 sesiones y stride 20. El índice downstream usa 60
sesiones, stride 1 y solo termina en targets válidos. Ambos excluyen las primeras
20 sesiones de validation y test, permanecen dentro de un split y no materializan
tensores.

## Benchmark

Los 15 retornos diarios se escalan por serie con train. Tres máscaras de
calendario conservan solo la última sesión semanal, mensual o trimestral. La
verdad diaria y el input neutralizado son artefactos distintos. El manifest de
test queda congelado por hash y seed 20260731.

## Límites de Fase 7

- No hay entrenamiento o muestreo de generadores.
- No hay datos sintéticos, constraints o proyecciones económicas.
- No hay mezclas real/sintético ni downstream.
- No hay indicadores técnicos adicionales.
- Los outputs completos permanecen locales e ignorados.

La Fase 8 y todas las fases posteriores quedan fuera de alcance hasta PR, CI y
merge de esta fase.
## Fase 8 — Motor de restricciones

La capa `synthfinance.constraints` se sitúa después de la inversión de las
transformaciones y antes de cualquier generador futuro. Sus dependencias son
unidireccionales: lee los registries congelados de macro, fundamentales y
transformaciones; no lee ventanas, no descarga datos y no conoce modelos.

```text
registry congelado
        │
        ▼
ConstraintSpec (25/25) ──► inversión a unidades originales / float64
        │                                  │
        ├── bridge_reconstruction          ├── bounds explícitos
        └── causal_nowcast                 ├── endpoint/suma/promedio/referencia
                                           └── residual, coste, warnings, lineage
```

Bridge es retrospectivo y un guard impide su uso downstream. Causal rechaza
anchors futuros. Las agregaciones usan calendario civil; NYSE solo reaparecerá
cuando una trayectoria ya construida se alinee con fechas de decisión.

No existe una identidad dura assets/liabilities/equity. Implied liabilities es
un diagnóstico no entrenable que nunca modifica magnitudes.

## Fase 9 — Frontera generativa común

`synthfinance.models` consume artifacts de Fase 7 y delega la proyección en la
capa común de Fase 8:

```text
panel transformado + índice ──> materializador ──> WindowBatch [B,T,28]
                                                   │
                                            generador (raw only)
                                                   │
                                                   ▼
                                      RawGeneratedBatch [S,B,T,25]
                                                   │
                                inverse transform + constraints
                                                   ▼
                                          GeneratedBatch auditable
```

Registry, seeds y checkpoints no importan frameworks pesados. Los cuatro slots
son neutrales y stubs. El contrato soporta `civil_daily` y `XNYS`, pero nunca
mezcla calendarios dentro de un batch.

## Fase 10 — Baseline simple y rejilla civil

`baseline_simple` implementa el contrato 2.0.0 desde un registry de referencia
separado. Consume eventos oficiales nativos, el estado de transformaciones y
el motor de constraints, sin modificar los cuatro slots avanzados.

```text
eventos oficiales train --> calibración robusta y fallbacks
                                      |
índice civil 365/28 --> materialización [B,365,28]
                                      |
                               baseline raw [S,B,365,25]
                                      |
                      inversión + constraints de Fase 8
                                      v
                         GeneratedBatch [S,B,365,25]
```

Los retornos XNYS se alinean hacia atrás como contexto conocido, registrando
staleness y evento nuevo, pero nunca se generan. Bridge y causal se materializan
por separado; solo causal train puede alimentar futuras mezclas.

## Fase 11 — Downstream común

El downstream consume exclusivamente ventanas originales train/validation de 60 sesiones. Un
lector PyArrow aplica el filtro de split antes de materializar y un guard central impide que test
entre en dataset, transforms, fit, early stopping, selección, evaluación o escritura.

```text
panel transformado + índice 60/1 --filtro train/validation--> [B,60,156]
                                                               |
                         train_mean / Ridge / causal TCN pequeña
                                                               |
                           selección independiente por dos tareas
```

El schema contiene 28 valores, contextos certificados y 25 `generated_mask`. Ticker/sector son
one-hot estáticos. La selección es real-only; el adapter sintético se valida solo como contrato
causal y no participa en el fit. PyTorch está aislado en el extra `downstream`.
