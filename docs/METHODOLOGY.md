# Metodología común

## Pregunta científica

La pregunta común es si una representación sintética causal de variables macroeconómicas y fundamentales aporta utilidad para predecir resultados financieros futuros, manteniendo idénticos datos, calendario, downstream y protocolo de validación para todos los generadores.

Las hipótesis se separan:

1. la información macro/fundamental original aporta utilidad frente a contexto de mercado únicamente;
2. sustituir esa información por trayectorias sintéticas puede conservar o mejorar la utilidad del mismo probe feature-dependent;
3. una mejora del probe no implica por sí sola superar un control incondicional o económico.

## Universo y fuentes

Periodo común: 2010-01-01 a 2026-01-23.

- Energy: CVX, DVN, OXY, CTRA, OKE y HAL.
- Utilities: CNP, D, PEG, AEE, EIX y AEP.
- Contexto de mercado: retorno propio, SPY y ETF sectorial XLE o XLU.
- Macro: 15 variables nativas, cinco globales, cinco Energy y cinco Utilities.
- Fundamentales: diez magnitudes trimestrales SEC para las 12 empresas.

Los registries ejecutables son `configs/data/macro_mvp.yaml`, `configs/data/fundamentals_pilot.yaml` y `configs/data/market_universe.yaml`. Los datos fuente permanecen read-only y los outputs completos están ignorados por Git.

El universo es fijo para investigación; no representa históricamente todos los sectores. Entre las limitaciones conocidas están el sesgo de supervivencia y la cobertura irregular por ticker-feature.

### Limitación `release_aware_latest_vintage`

Las 15 series macro utilizan `release_aware_latest_vintage` para el alcance del taller. El pipeline respeta la fecha de publicación o disponibilidad definida por la fuente y por el lag documentado, pero no reconstruye first-release vintages completos para todas las series y fechas. Los valores históricos descargados pueden incorporar revisiones ya conocidas en ese vintage.

Por tanto, esta representación no debe describirse como PIT macro histórico estricto. Es una limitación metodológica consciente aprobada en [ADR 0003](DECISIONS/0003-macro-scope-realignment.md), ejecutada por [macro_mvp.yaml](../configs/data/macro_mvp.yaml) y explicada en [DATA_PIPELINE](DATA_PIPELINE.md#macro-nativo). No se atribuyen al pipeline capacidades ALFRED que esos contratos no certifiquen.

## Point-in-time y temporalidad

La regla central es:

```text
source_available_at_ts <= decision_timestamp
```

Los joins as-of usan el dato más reciente legalmente disponible. Un amendment o restatement solo altera el estado desde su `available_at_ts`. La selección fundamental elige primero el `period_end` más reciente disponible y, dentro de él, desempata por `available_at_ts`, `version_number` y `accession_number`.

Los splits son cronológicos y proceden de `configs/splits/default.yaml`; el embargo es de 20 sesiones. Train ajusta parámetros; validation permite las decisiones expresamente aprobadas; test permanece `sealed_not_evaluated`.

## Dos calendarios

- `civil_daily`: trayectorias latentes macro y fundamentales, incluidos fines de semana y festivos.
- `XNYS`: mercado, decisiones, ventanas downstream y targets.

Las covariables de mercado se alinean hacia atrás sobre calendario civil, feature por feature: se conserva la última observación válida, se marca por separado si llegó una observación válida nueva y aumenta staleness sin inventar retornos. Un missing no avanza el contexto.

### Glosario de calendarios

| Término | Significado |
|---|---|
| `civil_daily` | Nombre contractual activo de la rejilla civil diaria de las trayectorias generativas. |
| `calendar_day` | Alias legacy de `configs/project.yaml`; no prevalece sobre el contrato específico del componente. |
| `XNYS` | Identificador contractual del calendario de sesiones de mercado de Nueva York. |
| `NYSE` | Término humano o legacy usado en textos/configuración general; no sustituye al identificador contractual. |
| `US_EQUITY_XNYS_XNAS` | Scope operativo común de decisión cuando un componente alinea símbolos XNYS y XNAS según los contratos de mercado. No afirma que XNYS y XNAS sean calendarios idénticos. |

La precedencia es: contrato o configuración específica del componente > configuración general del proyecto > prosa legacy.

## Targets financieros

Para cada empresa y fecha de decisión, el horizonte comprende exactamente las sesiones `t+1` a `t+20`. Con `adjClose` como total-return price:

```text
r[t+j] = log(adjClose[t+j] / adjClose[t+j-1])
RV20[t] = sqrt((252 / 20) * sum(r[t+j]^2, j=1..20))
future_total_return_20d[t] = adjClose[t+20] / adjClose[t] - 1
```

Un target es inválido si faltan sesiones o precios, si el horizonte está incompleto o cruza splits. Las 720 filas inválidas se preservan upstream y no son endpoints downstream.

## Transformaciones y missing

`configs/data/panel_transforms.yaml` es la autoridad ejecutable de transforms model-ready. Las declaraciones de registries describen semántica nativa, pero no reemplazan ese contrato.

- no negativos: `log1p` cuando lo establece el contrato;
- valores con signo: `asinh` cuando corresponde;
- escalado robusto train-only con mediana e IQR;
- fundamentales escalados por ticker × feature;
- macro y mercado escalados por feature;
- fallback explícito cuando IQR es cero y soporte de inversa.

No se imputa, interpola ni winsoriza. Missing observado recibe valor neutral con `observed_mask=0`. Una variable sectorial no aplicable lleva `applicable_mask=0` y no se interpreta como missing.

## Constraints

Las 15 macro y diez fundamentales tienen política explícita: `stock_endpoint`, `reference_value`, `flow_sum` o `flow_average`. La proyección se hace en unidades originales y `float64`, conserva raw/projected y reporta residual, tolerancia, coste y warnings.

- `causal_nowcast`: solo anchors publicados hasta el as-of; único modo downstream.
- `bridge_reconstruction`: puede usar ambos extremos conocidos; solo evaluación retrospectiva.

No se fabrica liabilities. `assets - equity` puede ser diagnóstico de implied liabilities, nunca feature ni constraint tautológico. Capex conserva el signo fuente.

## Contrato generativo

El contrato vigente 2.0.1 es agnóstico al framework:

- `WindowBatch`: `[B,T,28]`;
- 25 canales macro/fundamentales generables;
- tres retornos de mercado como conditioning causal, nunca output;
- `RawGeneratedBatch` y `GeneratedBatch`: `[S,B,T,25]`;
- semillas derivadas por SHA-256 desde base `20260731`;
- muestras, hashes, calendarios, modo y lineage explícitos.

La versión 2.0.1 cambia únicamente la semántica observable del carry civil
feature-specific. Mantiene 28 inputs, 25 outputs y ambos feature schema hashes;
los checkpoints 2.0.0 se rechazan sin migración implícita.

Los cuatro slots son neutrales. `baseline_simple` demuestra el circuito común con ventanas civiles de 365 días y stride 28; no determina la arquitectura individual.

## Downstream común

El dataset downstream usa ventanas XNYS de 60 sesiones, stride uno, sin padding y con 156 canales:

- 28 valores model-ready;
- 103 máscaras, staleness y event flags;
- 25 canales `generated_mask`.

Las tareas se entrenan por separado:

- volatilidad: `log(max(RV20, 1e-8))`, estandarizada con train;
- retorno: valor con signo, estandarizado con train.

Roles congelados:

- control incondicional: `train_mean` para ambas tareas;
- control económico: `volatility_persistence` para volatilidad y `train_mean` para retorno;
- utility probe: TCN c16/lr 0.001 para volatilidad y TCN c32/lr 0.0003 para retorno.

Los probes se seleccionaron con datos originales train/validation antes de cualquier comparación sintética. Los feature sets contractuales son `market_only`, `original_macro_fundamentals` y `synthetic_macro_fundamentals`.

## Evaluación y test sellado

Las comparaciones individuales deben mantener arquitectura, seeds, fechas y mercado real constantes, sustituir solo los 25 canales generables y conservar cada `sample_id`. No hay cinco ratios obligatorios por defecto.

Validation permanece real. Test no se materializa, no se predice, no se usa para selección y no se evalúa hasta autorización conjunta posterior. La primera evaluación oficial debe ejecutarse una sola vez con protocolo y contribuciones congelados.

## Limitaciones

- la política macro `release_aware_latest_vintage` puede incorporar revisiones y no es una reconstrucción PIT estricta de primeras publicaciones;
- no existe verdad diaria observable para muchas variables macro/fundamentales;
- las ventanas solapadas inducen dependencia estadística;
- el universo fijo limita generalización sectorial;
- CTRA/capex contiene 5 eventos y termina en el periodo 2016-12-31; D/capex contiene 41 eventos y termina en 2020-03-31;
- ese missing posterior no se imputa ni se rellena: se conserva mediante masks y staleness, y cualquier dato sintético futuro no debe presentarse como un estado financiero observado verdadero;
- la evidencia detallada de capex permanece en [MODELING_PIPELINE](MODELING_PIPELINE.md#common-downstream), en [PIPELINE_VALIDATION_HISTORY](archive/PIPELINE_VALIDATION_HISTORY.md#cobertura-y-trazabilidad) y en los quality reports locales ignorados;
- `baseline_simple` es deliberadamente sencillo;
- los utility probes miden sensibilidad/utilidad bajo un downstream fijo, no calidad total de una trayectoria;
- hashes y provenance aseguran identidad técnica, no validez causal por sí solos.
