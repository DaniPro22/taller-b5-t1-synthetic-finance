# ADR 0008 — Método simple y rejilla generativa civil

- Estado: **Accepted**
- Fecha: 2026-08-08
- Contrato generativo: `2.0.0` (inalterado)

## Contexto

La Fase 9 congeló entradas `[B,T,28]`, salidas `[S,B,T,25]` y declaró que las
trayectorias macro y fundamentales se generan en calendario civil. Fase 7
mantiene un índice de 252 sesiones XNYS que sigue siendo válido y no se
reescribe. No puede reinterpretarse como 252 días civiles.

## Decisión

1. Se añade `civil_generative_window_index.parquet`: ventanas de 365 días
   civiles consecutivos, stride 28 días, sin padding y descartando incompletas.
2. El índice XNYS anterior de 252 sesiones permanece intacto y con su uso y
   hashes históricos. Los generadores macro/fundamentales consumen el nuevo.
3. `stock_endpoint` genera un nivel diario latente con anchor puntual.
   `reference_value` genera un nivel/estado y nunca una suma. `flow_sum`
   genera contribuciones diarias al total. `flow_average` genera niveles cuyo
   promedio civil puede cerrarse contra el agregado.
4. Conditioning conocido, aplicabilidad, anchors puntuales, contextos de
   agregado y posiciones a generar son conceptos distintos. Una cifra de
   filing repetida as-of no se convierte en observación diaria.
5. Los retornos propios, SPY y ETF sectorial son contexto XNYS alineado hacia
   atrás: después de la primera observación son conocidos; un flag separado
   distingue una observación nueva de un valor ya conocido. Nunca se generan.
6. `baseline_simple` implementa la interfaz 2.0.0 en un registry de referencia
   separado. Los cuatro slots avanzados permanecen exactamente inalterados.
7. El ajuste estructural usa solo eventos oficiales de train deduplicados.
   Validation elige únicamente un multiplicador en una rejilla fija; test no
   participa en fit.
8. Bridge puede usar ambos extremos y queda prohibido downstream. Causal exige
   `as_of_timestamp`, prohíbe anchors/agregados futuros y es el único modo
   utilizable posteriormente en downstream.
9. El modelo entrega solo `raw_model_values`. La capa común invierte transforms
   y aplica las restricciones de Fase 8 en unidades originales y `float64`.
10. La auditoría previa a PR demostró que la NLL seguía descendiendo
    materialmente en 2.0. Al no existir justificación previa para usarlo como
    cap, la rejilla se amplía una única vez con `2.5`, `3.0` y `4.0`.
    Validation selecciona 4.0, todavía en el borde. Se conserva como mejor
    candidato de la rejilla autorizada y se registra un warning de borde; no se
    presenta como mínimo interior ni se amplía otra vez en esta fase.
11. Una MAD cero de cambios no basta para declarar una feature constante. Si
    existen innovaciones no nulas, se usa la MAD escalada de residuos no nulos.
    Solo la dispersión exactamente cero activa innovación cero.
12. La calibración usa la NLL gaussiana completa por evento en espacio
    model-ready: `0.5 * (log(2*pi) + log(variance) + residual^2/variance)`.
    Bajo la dinámica de innovaciones diarias independientes,
    `predictive_scale = innovation_scale_daily * sqrt(horizon_days) * m`, con
    suelo positivo `1e-6`. Validation selecciona `m`; no se usa test.
13. La identidad reproducible del índice civil es un hash semántico de su
    geometría y contenido canónico. Los hashes de configuración completa,
    lineage de ejecución y metadatos del writer no forman parte de `window_id`.
    El SHA-256 binario del Parquet se conserva como evidencia secundaria.

## Reconciliación contractual posterior

La referencia a 2.0.0 anterior conserva el contexto histórico de Fase 10. La
remediación pre-release 2.0.1 formaliza la distinción que este baseline ya
requería entre contexto conocido y observación nueva, y corrige el caso
feature-specific: una fila de mercado con `observed_mask=0` no puede avanzar
la última observación válida ni convertir un cero neutral en contexto. El
baseline vigente declara 2.0.1; no cambian sus 28 inputs ni 25 outputs.

## Consecuencias

El baseline es transparente y reproducible, pero deliberadamente limitado. No
afirma observar verdad diaria macro/contable. Los outputs raw y proyectados,
masks, seeds, modos, hashes y lineage permanecen auditables.

El multiplicador 4.0 indica que el baseline simple necesita más dispersión que
la rejilla inicial; no demuestra optimalidad fuera de la rejilla ni autoriza a
usar test. La limitación queda visible para la evaluación posterior.

La media NLL queda dominada por shocks fundamentales extremos de validation,
principalmente deuda de HAL y equity/deuda de OXY. La auditoría confirmó que
son eventos SEC únicos evaluados en escala model-ready, no un error de unidades
USD ni una duplicación as-of. Se conservan sin clipping y con diagnóstico por
evento, por feature y por constraint.

## Alternativas rechazadas

- Reinterpretar 252 sesiones como 252 días civiles.
- Usar el estado as-of repetido para estimar cientos de observaciones.
- Tratar aggregates como observaciones puntuales diarias.
- Añadir el baseline a los cuatro slots avanzados.
- Aplicar constraints dentro del generador o usar frameworks pesados.
