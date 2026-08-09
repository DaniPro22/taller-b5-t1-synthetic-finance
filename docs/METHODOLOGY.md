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

El universo es fijo para investigación; no representa históricamente todos los sectores. Entre las limitaciones conocidas están el sesgo de supervivencia, cobertura irregular y el escaso capex de CTRA y D después de sus últimas observaciones certificadas.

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

Las covariables de mercado se alinean hacia atrás sobre calendario civil: se conserva el último retorno conocido, se marca si llegó una observación nueva y aumenta staleness sin inventar retornos.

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

El contrato 2.0.0 es agnóstico al framework:

- `WindowBatch`: `[B,T,28]`;
- 25 canales macro/fundamentales generables;
- tres retornos de mercado como conditioning causal, nunca output;
- `RawGeneratedBatch` y `GeneratedBatch`: `[S,B,T,25]`;
- semillas derivadas por SHA-256 desde base `20260731`;
- muestras, hashes, calendarios, modo y lineage explícitos.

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

- no existe verdad diaria observable para muchas variables macro/fundamentales;
- las ventanas solapadas inducen dependencia estadística;
- el universo fijo limita generalización sectorial;
- algunos ticker-feature tienen cobertura escasa;
- `baseline_simple` es deliberadamente sencillo;
- los utility probes miden sensibilidad/utilidad bajo un downstream fijo, no calidad total de una trayectoria;
- hashes y provenance aseguran identidad técnica, no validez causal por sí solos.
