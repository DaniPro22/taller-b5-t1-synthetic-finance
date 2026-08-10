# Manual de equipo — Taller B5-T1 Synthetic Finance (`v0.1.0-common-base`)

Este documento es autocontenido: no requiere leer el historial de PRs ni `docs/archive/` para empezar a trabajar. Está pensado para que cualquiera de los cuatro integrantes pueda implementar su generador partiendo únicamente de este manual, `AGENTS.md` y `docs/TEAM_HANDOFF.md`.

---

## 1. Resumen ejecutivo

La base común (Fases 0–11) está terminada y congelada en el tag `v0.1.0-common-base` (commit `065c9423c9f8a2a2c327525537883b53226e9e72`, rama `develop`, árbol limpio). Ofrece:

- un pipeline point-in-time (PIT) verificado de macro, fundamentales, mercado y targets para 12 empresas Energy/Utilities (2010–2026);
- un panel model-ready reversible (48.468 filas × 145 columnas) con transformaciones, ventanas y máscaras congeladas;
- un motor de restricciones económicas/contables auditable (25/25 variables);
- un contrato generativo único `2.0.1` (`[B,T,28] → [S,B,T,25]`) con cuatro slots neutrales (`generator_a`–`generator_d`) y un baseline de referencia (`baseline_simple`);
- un downstream financiero común (`[B,60,156]`) con arquitectura, controles y utility probes ya seleccionados usando exclusivamente datos reales, y con el split `test` sellado (`sealed_not_evaluated`).

**Lo que falta** es exactamente el trabajo de los cuatro integrantes: implementar y entrenar sus generadores (Fase 12), y la posterior integración común de mezclas real/sintético y comparación (Fase 13). Ningún resultado final —curvas de entrenamiento, datos sintéticos, comparativas— existe todavía.

---

## 2. El problema financiero

Las variables macroeconómicas (PIB, CPI, nóminas, producción industrial, existencias de crudo, generación eléctrica…) y los estados financieros trimestrales de una empresa cotizada **no se publican a diario**. Se publican semanal, mensual o trimestralmente, y con retraso: la fecha en que un dato "existe" (`period_end`) no es la fecha en que se puede usar legalmente (`available_at_ts`). Un modelo financiero diario solo puede consumir esa información como un "escalón": el último valor publicado se mantiene constante hasta la siguiente publicación (esto es exactamente el `panel_original_asof.parquet` de la Fase 6). Es correcto y no tiene leakage, pero pierde granularidad.

La pregunta científica del taller es si sustituir ese escalón por una **trayectoria diaria latente sintética** —generada por un modelo condicionado únicamente en información realmente disponible hasta cada fecha— conserva las propiedades contables/macroeconómicas de las observaciones oficiales y, además, **mejora la predicción financiera downstream** (volatilidad realizada y retorno a 20 sesiones) frente a usar solo el escalón original.

Dos afirmaciones que **no** deben confundirse:

- **"Conservar las propiedades"** significa que, si se reagregase la trayectoria sintética a la frecuencia original (endpoint trimestral, suma mensual, promedio…), el resultado se aproxima al valor oficial dentro de una tolerancia auditable — esto es lo que hace la capa de `constraints` (Fase 8).
- Esto **no** significa que exista una observación oficial diaria real. No hay "verdad diaria" para el CPI ni para la deuda de una empresa; la trayectoria diaria es una hipótesis latente, nunca un hecho observado. El repositorio lo declara explícitamente en `docs/METHODOLOGY.md`.

El beneficio que se pretende demostrar es downstream: si el generador captura correctamente la dinámica intra-periodo (aunque no sea observable), el modelo de volatilidad/retorno que consume esas trayectorias como *features* condicionantes puede mejorar frente a un modelo que solo ve el escalón original, o frente a un control que ni siquiera usa macro/fundamentales. Esa comparación exacta está congelada en `docs/DECISIONS/0009-common-downstream.md` mediante tres roles (control incondicional, control económico, utility probe) y tres *feature sets* (`market_only`, `original_macro_fundamentals`, `synthetic_macro_fundamentals`).

---

## 3. Arquitectura completa

```text
fuentes raw/read-only (FRED, EIA, SEC/EDGAR, Tiingo)
  -> disponibilidad y normalización PIT (Fases 2-5)
  -> macro + fundamentales + mercado + targets (frecuencia nativa)
  -> panel original as-of  [48.468 x 395]           (Fase 6)
  -> panel model-ready     [48.468 x 145]            (Fase 7, fit train-only)
  -> índices de ventanas (civil 365/28, XNYS 60/1, XNYS legado 252/20)
  -> motor de constraints  [25 variables]             (Fase 8)
  -> contrato generativo 2.0.1  [B,T,28] -> [S,B,T,25] (Fase 9)
        |             |            |            |            |
   generator_a   generator_b  generator_c  generator_d  baseline_simple
     (stub)         (stub)      (stub)       (stub)     (implementado)
  -> inversión de transforms + proyección de constraints (capa común)
  -> adaptador sintético causal downstream
  -> downstream común [B,60,156]: 2 tareas x 3 roles     (Fase 11)
```

Componentes por capa:

```text
configs/data/{macro_mvp,fundamentals_pilot,market_universe,panel_original,panel_transforms}.yaml
configs/{splits,windows,benchmark,constraints,models,downstream,targets}/*.yaml
        |
        +-- src/synthfinance/data/       (calendarios, PIT, macro, fundamentales, mercado, panel, transforms, ventanas, benchmark)
        +-- src/synthfinance/constraints/ (aggregation, base, economic, projection, registry)
        +-- src/synthfinance/models/      (contracts, base, checkpoints, seeding, registry, reference_registry,
        |                                   materialization, postprocessing, baseline/, generator_a..d/)
        +-- src/synthfinance/downstream/  (contracts, dataset, features, models, trainer, evaluation, pipeline, storage)
```

**Frontera de fases** (ADR 0010): Fases 0–11 = base común, congelada; Fase 12 = individual (generadores); Fase 13 = resultados individuales + consolidación conjunta; Fase 14 = validación end-to-end del equipo; Fase 15 = release final. La numeración histórica llegaba a 15 porque describía el ciclo completo del taller, no porque las 15 fases fueran construcción de infraestructura común — este malentendido quedó aclarado explícitamente por ADR 0010.

---

## 4. Fases 0–11, una a una

> Fuente: reconstrucción verificada contra código, configs, tests y datos locales certificados (no solo documentación). Cada fase se muestra en el formato Objetivo / Inputs / Outputs / Implementación / Decisiones metodológicas / Supuestos financieros / Supuestos matemáticos-estadísticos / PIT y leakage / Resultados cuantitativos / Limitaciones / Estado final.

### Fase 0 — Bootstrap, estructura, entorno y CI

**Objetivo**: fijar un entorno Python 3.11 reproducible, estructura de paquete instalable, CLI, logging y CI en dos SO antes de tocar ningún dato.
**Inputs**: `requirements-lock.txt`, `pyproject.toml`, `scripts/bootstrap.{ps1,sh}`, `.env`/`.env.example`, `configs/project.yaml`.
**Outputs**: paquete `synthfinance` instalable (editable, `--no-deps`), CLI Typer, workflow `.github/workflows/ci.yml` con jobs `common-base` y `downstream-extra` en `ubuntu-latest`/`windows-latest`.
**Implementación**: `src/synthfinance/settings.py`, `cli.py`, `logging_utils.py`, `reproducibility.py`. Tests: `test_settings.py`, `test_logging_utils.py`, `test_cli_smoke.py`, `test_reproducibility.py`.
**Decisiones metodológicas**: ADR 0001 fija Python 3.11 explícito (no el sistema global), `requirements-lock.txt` como lock legible, Typer/Pydantic/PyYAML. `pyproject.toml` fija `requires-python=">=3.11,<3.12"`.
**Supuestos financieros**: ninguno, es infraestructura pura.
**Supuestos matemáticos**: dtype por defecto `float32`; timezone de almacenamiento `America/New_York`/UTC.
**PIT y leakage**: no aplica directamente; activa los flags globales `fail_on_pit_violation`/`fail_on_schema_violation` que las fases siguientes deben respetar.
**Resultados cuantitativos**: paquete `0.1.0.dev1`; `seed: 42` genérico de proyecto (distinto del `base_seed: 20260731` del contrato generativo — ningún pipeline de modelos usa el primero, verificado por grep).
**Limitaciones**: ninguna bloqueante.
**Estado final**: `COMPLETE`.

### Fase 1 — Contratos temporales, calendarios, splits y PIT

**Objetivo**: establecer la regla PIT central, dos calendarios y splits cronológicos con embargo antes de ingerir datos de dominio.
**Inputs**: `configs/splits/default.yaml`, librería `exchange-calendars`.
**Outputs**: helpers `pit_asof_join`/`assert_no_pit_leakage`, calendarios civil/XNYS, schemas Pydantic base.
**Implementación**: `data/pit.py`, `data/calendars.py`, `data/splits.py`, `data/schemas.py`, `data/validation.py`. Tests: `test_pit_join.py`, `test_calendars.py`, `test_splits.py`, `test_schemas.py`, `test_no_leakage.py`, `test_registry.py`.
**Decisiones metodológicas**: splits congelados en `configs/splits/default.yaml` — train `2009-05-07..2018-12-31`, validation `2019-01-01..2021-12-31`, test `2022-01-01..2026-01-23`, embargo `20` sesiones. `date`/`period_end`/`reference_date`/`reference_end` rechazados en código como columnas de disponibilidad.
**Supuestos financieros**: la decisión de mercado ocurre después del cierre oficial; fundamentales/macro solo son "conocidos" tras `available_at_ts`.
**Supuestos matemáticos**: `pit_asof_join` es un merge_asof estrictamente hacia atrás; empates de misma clave/timestamp se consideran ambiguos y exigen regla explícita.
**PIT y leakage**: `assert_no_pit_leakage` se ejecuta automáticamente tras cada join; `embargo` es etiqueta intermedia, excluida de tablas canónicas.
**Resultados cuantitativos**: 9+6+6+5+3 tests de schemas/PIT/calendarios/splits/no-leakage, todos verdes.
**Limitaciones**: el calendario NYSE depende de que `exchange-calendars` mantenga el schedule oficial correcto — riesgo aceptado, no bloqueante (972 acciones corporativas y 34 cierres tempranos certificados posteriormente en Fase 5).
**Estado final**: `COMPLETE`.

### Fase 2 — Selección y contratos de fuentes macro

**Objetivo**: decidir de forma auditable qué 15 series macro usar, con qué fuente y política de disponibilidad, sin PIT ficticio.
**Inputs**: catálogo de 31 candidatos evaluados; FRED/ALFRED, EIA API v2.
**Outputs**: `configs/data/macro_mvp.yaml` (15 entradas, 5 global + 5 Energy + 5 Utilities), decisión `release_aware_latest_vintage` como modo obligatorio.
**Implementación**: decisión/config; ejecutada por `data/macro_ingest.py`, `data/macro_normalize.py`.
**Decisiones metodológicas**: ADR 0002 (`Proposed`, histórica) bloqueó 8 de 18 conceptos originales por falta de metadata PIT verificable. ADR 0003 (`Accepted`) la sustituyó: corrigió una mala interpretación de `output_type` de ALFRED, detectó que 4 códigos "FRED" Energy no existen en FRED (son facets EIA), y fijó `release_aware_latest_vintage` como modo obligatorio, dejando `strict_historical_vintages` como extensión opcional.
**Supuestos financieros**: exposición Energy/Utilities vía proxies sectoriales (crude stocks, gas storage, PPI energía, ventas eléctricas, generación neta) + 5 series macro globales.
**Supuestos matemáticos**: ninguna transformación aquí (es Fase 7); solo frecuencia nativa y política de disponibilidad (lag conservador desde `reference_end`, fin de día NY, en UTC).
**PIT y leakage**: `release_aware_latest_vintage` es explícitamente no-PIT-histórico-estricto; puede incorporar revisiones ya conocidas en el snapshot — declarado en cada observación, nunca ocultado.
**Resultados cuantitativos**: selección final 5/5/5 sobre 31 candidatos evaluados.
**Limitaciones**: `release_aware_latest_vintage` es la limitación central, consciente y aceptada por ADR.
**Estado final**: `COMPLETE` (ADR 0003 Accepted; ADR 0002 permanece `Proposed` como registro histórico reemplazado).

### Fase 3 — Dataset macro nativo certificado

**Objetivo**: materializar las 15 series macro en frecuencia nativa (sin interpolar a diario) en tres datasets certificados.
**Inputs**: `configs/data/macro_mvp.yaml`, adaptadores FRED/EIA.
**Outputs**: `macro_global_native.parquet` (**1.476×28**, verificado local), `macro_energy_native.parquet` (**2.896×28**), `macro_utilities_native.parquet` (**825×28**).
**Implementación**: `data/macro_ingest.py`, `macro_normalize.py`, `macro_pipeline.py`. CLI `build-macro-mvp`. Tests: `test_macro_ingest.py` (12), `test_macro_normalize.py` (2), `test_macro_pipeline.py` (2).
**Decisiones metodológicas**: FRED valida códigos y trata `.` como missing; EIA valida endpoint/campo/frecuencia/facets, pagina y rechaza duplicados. Exactamente 3 datasets por grupo, formato largo, `is_interpolated=false` siempre.
**Supuestos financieros**: las 15 series son contexto macro/sectorial, no exhaustividad económica.
**Supuestos matemáticos**: sin transformación; solo normalización de vintage y disponibilidad = fin de periodo + lag congelado.
**PIT y leakage**: filas posteriores al cutoff excluidas; no se crean observaciones entre periodos oficiales.
**Resultados cuantitativos**: shapes confirmados en disco, hashes documentados (`a75a7adb…`, `8e5836d7…`, `be8d9241…`).
**Limitaciones**: heredada de Fase 2; soporte ALFRED completo implementado pero no obligatorio.
**Estado final**: `COMPLETE`.

### Fase 4 — Piloto fundamental SEC nativo

**Objetivo**: adaptador read-only sobre la interfaz SEC certificada externa y selección train-only de 12 empresas y 10 magnitudes.
**Inputs**: interfaz SEC certificada (3.533×137, `AC3FAF67…`), `model_feature_contract.json` (95 features), `configs/data_sources/sec_fundamentals.yaml` (`access_mode: read_only`).
**Outputs**: `fundamentals_energy_native.parquet` (**3.456×30**, verificado local), `fundamentals_utilities_native.parquet` (**3.531×30**).
**Implementación**: `data/fundamentals_adapter.py`, `fundamentals_selection.py`, `fundamentals_pipeline.py`. CLI `build-fundamentals-pilot`. Tests: 2+3+10.
**Decisiones metodológicas**: ranking train-only (`feature_score = 100×(0.70·cobertura_eventos_train + 0.30·cobertura_ticker/CIK_train)`; `company_score` con pesos 0.55/0.15/0.15/0.10/0.05). Universo: Energy CVX/DVN/OXY/CTRA/OKE/HAL, Utilities CNP/D/PEG/AEE/EIX/AEP (OKE/HAL sustituyeron NOV/HP sin test; AEP sustituyó PCG sin validation). Clave lógica de 6 campos; nunca se deduplica solo por `period_end`. `total_liabilities` excluida por cobertura train 42,9%.
**Supuestos financieros**: 6 stocks vía `stock_endpoint`, 4 flujos trimestrales vía `flow_sum`; capex conserva signo fuente (nunca valor absoluto).
**Supuestos matemáticos**: ninguna transformación numérica aquí; desempate temporal por `(available_at_ts, version_number, accession_number)`.
**PIT y leakage**: `available_at_ts` nunca sustituido por `period_end`; amendments/restatements solo efectivos desde su propia disponibilidad.
**Resultados cuantitativos**: 43.614 eventos-feature auditados (39.195 primeras publicaciones, 4.419 versiones posteriores, 24 restatements con cambio de valor, 223 componentes de amendment).
**Limitaciones**: universo fijo, sesgo de supervivencia; **CTRA/capex termina en 2016-12-31 (5 eventos)**, **D/capex termina en 2020-03-31 (41 eventos)** — gaps preservados vía masks/staleness, sin imputación.
**Estado final**: `COMPLETE`.

### Fase 5 — Mercado, acciones corporativas y targets a 20 sesiones

**Objetivo**: precios diarios reproducibles (Tiingo EOD) para 12 empresas + XLE/XLU/SPY, y targets financieros sin leakage.
**Inputs**: Tiingo EOD API, `configs/data/market_universe.yaml`, `configs/targets/market_targets_20d.yaml`.
**Outputs**: `market_prices_daily.parquet` (**60.585×23**), `decision_calendar_nyse.parquet` (**4.039×6**), `market_targets_20d.parquet` (**48.468×12**).
**Implementación**: `data/market_ingest.py`, `market_targets.py`, `market_pipeline.py`, `market_registry.py`. CLI `build-market-targets`. Tests: 2+10+4.
**Decisiones metodológicas**: ADR 0004. Tiingo, 15 símbolos, 2010-01-01..2026-01-23. `adjClose` = total-return, usado una sola vez. `decision_timestamp` = cierre XNYS/XNAS + 1s. CTRA solo bajo ticker actual; COG alias documental nunca concatenado. AEP mantiene identidad NASDAQ en el scope operativo común.
**Supuestos financieros**: `adjClose` válido para RV20/retorno; XLE/XLU/SPY son benchmarks sin targets propios.
**Supuestos matemáticos**:
```text
r[t+j] = log(adjClose[t+j]/adjClose[t+j-1]), j=1..20
RV20[t] = sqrt((252/20) · Σ r[t+j]²)
future_total_return_20d[t] = adjClose[t+20]/adjClose[t] - 1
```
Inválido si falta cualquier sesión/precio en `t..t+20`, precio no positivo, o el horizonte cruza un split.
**PIT y leakage**: no se usan precios posteriores a `decision_timestamp` como features.
**Resultados cuantitativos**: 4.039 sesiones/símbolo, 34 cierres tempranos, cero gaps/duplicados; 972 acciones corporativas auditadas; 47.748 targets válidos, 720 inválidos.
**Limitaciones**: licencia Tiingo no permite redistribuir históricos completos; reproducibilidad depende de que Tiingo no corrija retroactivamente precios.
**Estado final**: `COMPLETE`.

### Fase 6 — Panel original wide y joins as-of

**Objetivo**: rejilla única `(decision_date, ticker)` uniendo macro+fundamentales+mercado+targets con joins PIT estrictos, sin transformar.
**Inputs**: outputs de Fases 3-5, `configs/data/panel_original.yaml`.
**Outputs**: `panel_original_asof.parquet` (**48.468×395**, verificado local), diccionario de 395 roles.
**Implementación**: `data/panel_pipeline.py`, `panel_registry.py`. CLI `build-original-panel`. Tests: 5+2.
**Decisiones metodológicas**: macro hacia atrás por `available_at_ts`; fundamentales seleccionan primero `period_end` más reciente, luego desempatan por versión/accession. Roles: 235 feature, 6 identifier, 8 label, 98 lineage, 48 trace_only.
**Supuestos financieros**: niveles de precio (`trace_only`) nunca entrenables sin transformación explícita.
**Supuestos matemáticos**: `staleness_calendar_days` = días civiles completos desde disponibilidad; flags de publicación son pulsos de una sola sesión.
**PIT y leakage**: cero violaciones PIT verificadas, cero staleness negativa, cero contaminación sectorial.
**Resultados cuantitativos**: train 27.168 filas (240 inválidas por frontera), validation 9.084 (240 inválidas), test 12.216 (240 inválidas por horizonte final incompleto). Máximo staleness fundamental: 3.252 días (capex CTRA).
**Limitaciones**: 720 targets inválidos preservados upstream, nunca endpoint de ventana downstream.
**Estado final**: `COMPLETE` (PR #8).

### Fase 7 — Transformaciones, ventanas, máscaras y benchmark

**Objetivo**: representación model-ready reversible train-only, ventanas certificadas, benchmark de reconstrucción con verdad diaria observable.
**Inputs**: panel original, `configs/data/panel_transforms.yaml`, `configs/windows/common.yaml`, `configs/benchmark/masked_daily.yaml`.
**Outputs**: `panel_transformed.parquet` (**48.468×145**), 138 scalers, índice generativo civil (**2.040×11**), índice downstream (**45.144×15**), índice legado XNYS (**1.968×11**), benchmark (**59.985 / 179.955 filas**).
**Implementación**: `data/transformations.py`, `windows.py`, `masking.py`, `benchmark_pipeline.py`. CLI `build-common-windows`, `build-masked-benchmark`. Tests: 6+3+2+3.
**Decisiones metodológicas**: ADR 0005. `log1p` para no-negativos, `asinh` para variables con signo. Mediana/IQR train-only, por feature (macro/mercado) o por (ticker,feature) (fundamentales). Fallback: IQR→MAD escalada→IQR de valores únicos→escala 1 solo con dispersión exactamente cero (caso auditado: CTRA-OCF).
**Supuestos financieros**: mercado entrenable = solo 3 log-retornos causales; `adjClose` usado una vez.
**Supuestos matemáticos**: `scaled=(transform(x)-mediana_train)/escala_train`; round-trip auditado sobre el float32 realmente persistido, tolerancia `1e-5 + 5e-6·|original|`.
**PIT y leakage**: fit exclusivamente train; ninguna ventana cruza split; embargo excluido de índices; primer retorno de cada (ticker,split) ausente.
**Resultados cuantitativos**: ventanas generativas 1.968 (1.212/300/456), downstream 45.144 (26.220/7.896/11.028); overlap adyacente downstream **98,333%**.
**Limitaciones**: el solapamiento ~98% reduce independencia estadística efectiva entre ventanas — aceptado y declarado.
**Estado final**: `COMPLETE` (PR #9).

### Fase 8 — Restricciones económicas y contables

**Objetivo**: política única auditable para proyectar trayectorias model-ready a unidades originales y verificarlas contra anchors oficiales.
**Inputs**: `configs/constraints/{macro,fundamentals,projection}.yaml`.
**Outputs**: 15 fixtures (15 passed), quality 25/25 sin gates fallidas.
**Implementación**: `constraints/{base,economic,aggregation,projection,registry}.py`. CLI `validate-constraints`. Tests: 5+4+5+7.
**Decisiones metodológicas**: ADR 0006. Proyección en unidades originales `float64`, raw/projected/residual/coste/warnings siempre conservados, sin clipping silencioso. Tolerancia `abs_tol + rel_tol·max(1,|anchor|)`. `implied_liabilities` diagnóstico no entrenable, nunca constraint tautológico.
**Supuestos financieros**: capex nunca usa valor absoluto; precio eléctrico mensual usa `flow_average` (definición oficial "average revenue per kWh").
**Supuestos matemáticos**: agregaciones sobre días civiles consecutivos; `causal_nowcast` rechaza la petición completa (no ignora silenciosamente) ante un anchor futuro.
**PIT y leakage**: clave causal `anchor.available_at_ts <= as_of_timestamp`; bridge puede violarla deliberadamente solo para reconstrucción retrospectiva, bloqueado para downstream.
**Resultados cuantitativos**: 25/25 variables con constraint auditado.
**Limitaciones**: coherencia contable deliberadamente parcial (sin `total_liabilities` independiente) — documentado, no bloqueante.
**Estado final**: `COMPLETE` (PR #10, CI Linux+Windows verde).

### Fase 9 — Contrato generativo 2.0.0 inicial y cuatro slots neutrales

**Objetivo**: congelar la frontera única entre datos/constraints comunes y las 4 futuras implementaciones, sin asignar arquitectura.
**Inputs**: panel transformado + índices Fase 7, registries de constraints.
**Outputs**: `generator_contract_quality.json` (`status: CERTIFIED`, `registered_slots: 4`, `models_trained: 0`), smoke `[2,3,28]→[2,2,3,25]`.
**Implementación**: `models/contracts.py`, `base.py`, `materialization.py`, `seeding.py`, `registry.py`, `validation.py`, `generator_{a,b,c,d}/__init__.py`. CLI `validate-generator-contract`. Tests: 8+4+3+8+1+8.
**Decisiones metodológicas**: ADR 0007. Corrección previa a PR: `1.0.0` exigía erróneamente `F_output==F_input==28`; se corrigió a `F_input=28`/`F_generated=25`, contrato `2.0.0`. 3 retornos estrictamente conditioning-only. Interfaz agnóstica a framework.
**Supuestos financieros**: solo las 25 variables macro/fundamentales son proyectables económicamente; los retornos nunca se generan sintéticamente.
**Supuestos matemáticos**: seeds SHA-256 (`sha256_uint64_big_endian_v1`), `hash()` de Python prohibido y ausente (verificado por grep).
**PIT y leakage**: materializador rechaza mezcla de splits y carga de test durante fit.
**Resultados cuantitativos**: `input_feature_count=28`, `generated_feature_count=25`, `conditioning_only_market_features=3`, `test_batches_used_during_fit=0`.
**Limitaciones**: el contrato 2.0.0 original tenía una inconsistencia de semántica de carry, reconciliada después por 2.0.1 (Fase 10/ADR 0010), sin reabrir esta fase.
**Estado final**: `COMPLETE` (PR #11).

### Fase 10 — `baseline_simple` y materialización civil

**Objetivo**: generador de referencia NumPy simple bajo el contrato vigente, sobre rejilla civil de 365 días, con máscaras Fase-10 adicionales.
**Inputs**: panel transformado, índice civil (nuevo), registries de constraints, `configs/models/baseline.yaml`.
**Outputs**: índice civil (**2.040×11**: train 1.260/validation 312/test 468), calibración (12.184 eventos deduplicados, 6.816 train + 2.269 validation evaluados).
**Implementación**: `models/baseline/{model,calibration,pipeline}.py`, `data/civil_materialization.py`, `models/reference_registry.py`. CLI `build-simple-baseline`. Tests: 4+10+6+2+3.
**Decisiones metodológicas**: ADR 0008. Ventanas civiles 365/28 congeladas en código (no solo doc). Ajuste con eventos oficiales de train deduplicados. Multiplicador de ruido seleccionado en validation, rejilla ampliada una única vez, `4.0` en el borde, etiquetado `boundary_selected_after_single_expansion` (no óptimo interior).
**Supuestos financieros**: el baseline no afirma observar verdad diaria macro/contable.
**Supuestos matemáticos**:
```text
predictive_scale = max(innovation_scale_daily · sqrt(horizon_calendar_days) · multiplier, 1e-6)
NLL = 0.5·(log(2π) + log(varianza) + residual²/varianza)
```
**PIT y leakage**: `causal_nowcast` valida cada anchor contra `as_of_timestamp`; missing no avanza el carry; bridge etiquetado y almacenado aparte.
**Resultados cuantitativos**: `selected_noise_multiplier=4.0`; NLL total en m=4.0 = 55.282,105 (fundamentales 99,952% del total, dominado por eventos SEC únicos de deuda HAL y equity OXY, no duplicados).
**Limitaciones — verificado en esta auditoría**: los JSON locales `baseline_manifest.json`/`baseline_quality.json` (ignorados por Git) siguen declarando `contract_version: "2.0.0"`, pendientes de regenerar bajo 2.0.1 antes de usarlos como referencia final — ya reconocido en `DATASET_REGISTRY.md`, no bloqueante (config/código ya operan bajo 2.0.1).
**Estado final**: `COMPLETE_WITH_WARNINGS`.

### Fase 11 — Downstream común, controles y utility probes

**Objetivo**: fijar arquitectura downstream, controles y utility probe con solo datos reales train/validation, antes de cualquier dato sintético, y sellar test.
**Inputs**: panel transformado, índice downstream, transform state, `configs/downstream/{common,model_candidates}.yaml`.
**Outputs**: schema de 156 canales (hash `713bcfb0…690`), selección de 54 filas (9 candidatos×3 seeds×2 tareas).
**Implementación**: `downstream/{contracts,dataset,features,models,trainer,evaluation,pipeline,storage}.py`. CLI `build-downstream-dataset`, `select-downstream-models`, `validate-downstream-contract`, `audit-downstream-utility`. Tests: 6+6+3+8+3+7+8 = 41.
**Decisiones metodológicas**: ADR 0009. Candidatos `{train_mean, Ridge α∈{0.01,0.1,1,10}, TCN causal c16/c32}`; selección real-only, 3 seeds, media por ticker equiponderada. Tres roles distintos (no "ganador global"): control incondicional=`train_mean`, control económico=`volatility_persistence` (volatilidad)/`train_mean` (retorno), utility probe=TCN c16-lr0.001 (volatilidad)/c32-lr0.0003 (retorno).
**Supuestos financieros**: `market_only`/`original_macro_fundamentals`/`synthetic_macro_fundamentals` son los tres feature-sets para Fase 12; mejorar el probe no implica superar el control incondicional.
**Supuestos matemáticos**: RV20 entrenado como `log(max(RV20,1e-8))` estandarizado train-only; retorno con signo estandarizado train-only; `volatility_persistence` = RV20 de los últimos 20 retornos propios hasta el endpoint (no entrenable).
**PIT y leakage**: guard central `SplitAccessGuard` (`authorized_test_evaluation=False` hardcodeado) verificado en código con 2-3 capas (petición, materialización, escritura).
**Resultados cuantitativos**: 156 canales (28+103+25); ventanas train 26.220/validation 7.896/test 11.028 (test solo conteo estructural); `volatility_persistence` validation RMSE log **0,453081** (mejor que `train_mean` 0,708254 y que el probe TCN 0,876094); `feature_sensitivity_status="responsive"`.
**Limitaciones**: capex CTRA/D bajo umbral de warning, masks preservan el gap; overlap 98,33% heredado de Fase 7; 720 filas target-inválido nunca endpoint.
**Estado final**: `COMPLETE` (PR #13; PR #20 posterior resolvió un fix de `fixture-safe validation` sin reabrir Fase 11 sustantivamente).

---

## 5. Decisiones financieras y matemáticas en profundidad

### 5.1 Point-in-time (PIT)

Invariante central:
```text
source_available_at_ts <= decision_timestamp
```
- **`available_at_ts`**: instante (UTC, timezone-aware) en que una observación pudo legalmente entrar en una decisión. Para macro: fecha de publicación o lag conservador documentado (`release_aware_latest_vintage`). Para fundamentales: momento de presentación del filing SEC.
- **`decision_timestamp`**: para mercado, el cierre de sesión XNYS + 1 segundo.
- **as-of backward**: `pit_asof_join` selecciona la fila más reciente cuyo `available_at_ts` no supera `decision_timestamp`. Nunca hacia delante.
- **Vintages/revisiones**: `release_aware_latest_vintage` usa la mejor fecha de disponibilidad defendible, pero el *valor* descargado puede incorporar revisiones posteriores conocidas — limitación consciente y documentada (ADR 0003), no un descuido.
- **Restatements**: un `10-Q/A` que corrige un trimestre genera una nueva fila con su propio `available_at_ts`; el estado as-of cambia solo desde esa fecha, nunca retroactivamente.
- **Embargo**: 20 sesiones NYSE al inicio de validation/test, además de la regla PIT fila a fila.

**Por qué `period_end` como disponibilidad sería leakage**: `period_end` describe el periodo económico, no cuándo se publicó. Entre el cierre de un trimestre y su publicación pasan típicamente 25-45 días (verificado en `data/sample/fundamentals_pilot_sample.csv`). Usar `period_end` como disponibilidad haría que un modelo "supiera" el día del cierre una cifra que en la realidad no se conocería hasta más de un mes después. Por eso `pit.py` rechaza explícitamente `date`, `period_end`, `reference_date`, `reference_end` como columnas de disponibilidad.

### 5.2 Calendarios

- **`civil_daily`**: todos los días naturales, incluidos fines de semana y festivos. Rejilla de generación de las 25 trayectorias sintéticas, porque esas magnitudes "existen" conceptualmente todos los días.
- **`XNYS`**: calendario de sesiones bursátiles de Nueva York (`exchange_calendars` real, no aproximación de días laborables). Rejilla del mercado, decisiones, ventanas downstream y targets.

Los retornos de mercado (own, SPY, ETF sectorial) se alinean *hacia atrás* sobre la rejilla civil (`align_market_to_civil`): se conserva la última observación válida como contexto conocido; un flag separado (`market_new_observation_flag`) distingue si ese día concreto llegó una observación *nueva*; un missing no avanza el contexto ni reinicia staleness; nunca se inventa un retorno de fin de semana/festivo. Esta reconciliación exacta es el cambio observable entre contrato 2.0.0 y 2.0.1 (ADR 0010).

### 5.3 Variables, shapes y contrato 2.0.1

**Input `WindowBatch` — 28 canales `[B,T,28]`**: 15 macro (5 global + 5 Energy + 5 Utilities) + 10 fundamentales (assets, equity, cash, long_term_debt, current_assets, current_liabilities, revenue, net_income, operating_cash_flow, capex) + 3 retornos de mercado (conditioning-only: propio, SPY, ETF sectorial). Hash: `393c3eac8b7955887b2429d6e486c9d13251273df5ddb84a33bd1d67aecdd59f`.

**Output — 25 canales `[S,B,T,25]`**: exactamente las 15 macro + 10 fundamentales. Los 3 retornos **nunca** se generan, proyectan, ni reciben constraints. Hash: `8750c1bae3cb9a33d2fddbb5cd5db1f1198bee6fdf033183417764483f1478d6`.

**Downstream — 156 canales `[B,60,156]`**: 28 valores model-ready + 103 máscaras/staleness/event-flags + 25 canales `generated_mask` (uno por variable generable, indica si esa posición fue sustituida por el adaptador sintético). El adaptador sintético puede reemplazar exactamente los 25 canales macro/fundamentales, preservando intactos los 3 retornos, los targets y el `sample_id`.

### 5.4 Semántica de constraints

- **`stock_endpoint`**: nivel en un instante (p. ej. `assets`). La trayectoria debe terminar exactamente en el valor oficial conocido en la fecha del anchor.
- **`reference_value`**: nivel/estado de referencia (p. ej. CPI); nunca se le exige que sume un agregado.
- **`flow_sum`**: flujo acumulado en un periodo (p. ej. `revenue`); los valores diarios son contribuciones cuya suma en el periodo civil cierra contra el agregado oficial (en modo bridge).
- **`flow_average`**: promedio de un periodo (p. ej. precio medio de electricidad); los valores diarios son niveles cuyo promedio cierra contra el agregado.

Ejemplo real: `assets` de CVX es `stock_endpoint`; si el 10-Q certifica 326.501.000.000 USD con `period_end=2025-09-30`, la trayectoria generada debe valer ese importe (dentro de tolerancia) en la fecha del anchor, sin conocerlo antes de su disponibilidad oficial. `revenue` es `flow_sum`; la suma de los ~90 valores diarios generados en el trimestre debe aproximarse al ingreso trimestral oficial.

**Por qué son necesarias**: sin esta capa, un generador podría producir trayectorias estadísticamente atractivas pero económicamente absurdas (deuda que nunca coincide con ningún balance real, ingresos cuya suma no tiene relación con la cifra oficial). Los constraints anclan la generación estadística a la realidad contable/macroeconómica conocida.

### 5.5 Transformaciones

- **Ajuste exclusivo con train**: mediana e IQR calculados solo con `split=train`; validation/test se transforman con esos parámetros congelados.
- **`log1p(x)=log(1+x)`**: magnitudes no negativas.
- **`asinh(x)=log(x+√(x²+1))`**: magnitudes con signo (equity, net income, OCF, capex) — preserva el signo, a diferencia de `log1p(|x|)`.
- **Escalado robusto**: `scaled=(transformed-mediana_train)/IQR_train`; macro/mercado por feature, fundamentales por (ticker,feature).
- **Fallback jerárquico**: si `IQR=0` → `1.4826×MAD`; si también es cero pero hay valores distintos → IQR de valores únicos; solo sin dispersión real → escala 1, `constant_feature=true`.
- **No imputación/no winsorización**: missing recibe valor neutro 0 + `observed_mask=0`.
- **Inversión antes de constraints**: cualquier valor generado debe invertirse (deshacer escalado + `expm1`/`sinh`/identidad) antes de proyectarse contra un anchor en unidades originales.

### 5.6 `baseline_simple`

Generador de referencia NumPy, registrado en `reference_registry` (separado de los 4 slots avanzados). Modo `causal_nowcast`: trayectoria construida hacia delante desde el último anchor conocido (drift + innovación gaussiana calibrada) — único modo válido para downstream. Modo `bridge_reconstruction`: interpola entre dos anchors conocidos, prohibido downstream porque usa información "futura" respecto a puntos intermedios.

```text
predictive_scale = max(innovation_scale_daily · sqrt(horizon_calendar_days) · multiplier, 1e-6)
NLL = 0.5 · (log(2π) + log(varianza) + residual_model_ready² / varianza)
```

`sqrt(horizon_calendar_days)` traduce una escala de innovación diaria a un horizonte de varios días bajo el supuesto de innovaciones diarias independientes (la desviación típica de una suma de variables independientes crece con la raíz del número de pasos). El multiplicador se elige solo con validation, minimizando la NLL media; el resultado histórico certificado es `4.0`, en el borde de una rejilla ampliada una única vez — una limitación reconocida explícitamente, no un error oculto.

### 5.7 Downstream financiero

Dos tareas independientes sobre ventanas causales XNYS de 60 sesiones, stride 1: **RV20** (`log(max(RV20,1e-8))`, estandarizado train) y **retorno acumulado a 20 sesiones** (con signo, estandarizado train). Con stride 1, ventanas consecutivas comparten 59/60 sesiones (~98,3% de solapamiento) — dependencia estadística documentada, relevante para interpretar cualquier intervalo de confianza calculado sobre las 45.144 ventanas.

Candidatos comunes: `train_mean`, Ridge NumPy (`α∈{0.01,0.1,1,10}`), TCN causal (2 bloques residuales, kernel 3, dilations `[1,2]`, dropout 0.1). `volatility_persistence`: predictor no entrenable basado en los últimos 20 retornos propios conocidos — resultó ser, en validation real-only, el mejor predictor observado para volatilidad.

Roles fijados **antes de ver ningún dato sintético**:

| Rol | Volatilidad | Retorno |
|---|---|---|
| Control incondicional | `train_mean` | `train_mean` |
| Control económico | `volatility_persistence` | `train_mean` |
| Utility probe | TCN c16, lr 0.001 | TCN c32, lr 0.0003 |

**No confundir "selección de control/probe" con "resultado final sobre sintético"**: los RMSE citados (0,453081 / 0,708254 / 0,876094) son resultados *reales-only*; ningún dato sintético ha entrado todavía en esta comparación.

---

## 6. Datasets — tabla maestra

Fuente: `docs/DATASET_REGISTRY.md` (2026-08-10), verificado contra `DATA_PIPELINE.md`, `MODELING_PIPELINE.md`, ADRs, y contra shapes reales leídos localmente donde fue posible. Todas las rutas bajo `data/processed/` son locales e ignoradas por Git.

| Dataset | Ruta | Fuente | Shape/hash | PIT / rol |
|---|---|---|---|---|
| Interfaz SEC certificada | `${SEC_FUNDAMENTALS_ROOT}/…/fundamental_features_event_pit.parquet` | SEC/EDGAR (externa, read-only) | 3.533×137; `ac3faf67…1ee4` | fuente, no derivada |
| Macro global/Energy/Utilities | `data/processed/macro/native/*.parquet` | FRED/EIA | 1.476×28 / 2.896×28 / 825×28 | `release_aware_latest_vintage` |
| Fundamentales Energy/Utilities | `data/processed/fundamentals/native/*.parquet` | interfaz SEC | 3.456×30 / 3.531×30 | PIT estricto |
| Precios EOD | `data/processed/market/native/market_prices_daily.parquet` | Tiingo EOD | 60.585×23 | PIT, no redistribuible |
| Calendario de decisión | `.../decision_calendar_nyse.parquet` | XNYS/XNAS | 4.039×6 | — |
| Targets de mercado | `data/processed/market/targets/market_targets_20d.parquet` | `adjClose` | 48.468×12 | label, nunca feature |
| Panel original wide | `data/processed/panel/original/panel_original_asof.parquet` | macro+fundamentales+mercado | 48.468×395 | as-of, 0 violaciones PIT |
| Panel transformado | `data/processed/transforms/panel_transformed.parquet` | panel original | 48.468×145 | fit train-only |
| Estado de transformaciones | `.../panel_transform_state.json` | fit train-only | 138 scalers | inversión en constraints |
| Índice generativo civil | `data/processed/windows/civil_generative_window_index.parquet` | splits + calendario civil | 2.040×11 (1.260/312/468) | entrada de generadores |
| Índice downstream | `.../downstream_window_index.parquet` | panel transformado | 45.144×15 (26.220/7.896/11.028) | Fase 11 |
| Índice generativo legado XNYS | `.../generative_window_index.parquet` | panel transformado | 1.968×11 (1.212/300/456) | preservado, no reemplazado |
| Benchmark (verdad/input/máscaras) | `data/processed/benchmark/*.parquet` | Tiingo `adjClose` | 59.985 / 179.955 / 179.955 filas | verdad oculta separada del input |
| Constraint quality/manifest | `data/processed/constraints/*.json` | motor de proyección | 25/25, cero gates fallidas | — |
| Schema downstream | `data/processed/downstream/downstream_feature_schema.json` | contratos Fases 7-10 | 156 canales; `713bcfb0…690` | congelado |
| Selección downstream | `.../model_selection_results.parquet` | original train/validation | 54 filas (9×3×2) | real-only, sin test |
| Muestras públicas | `data/sample/*.csv` (3 archivos) | — | pequeñas | versionadas en Git |

**Capas**: fuente (SEC externa) → nativos (Fases 3-5) → derivados/model-ready (Fases 6-7) → certificación/metadata (Fases 8-11) → datos sintéticos futuros (no existen todavía; `panel_simple_causal/` es solo un smoke de `baseline_simple`, no una contribución individual).

**Licencias**: condiciones de FRED/EIA/SEC marcadas `not centrally recorded` en `DATASET_REGISTRY.md` — deuda de handoff no bloqueante a resolver antes de la release. Tiingo tiene condición explícita: no redistribuir históricos completos (ADR 0004); cada integrante regenera con su propia clave o recibe el bundle privado (§10).

---

## 7. Contratos — resumen operativo

| Contrato | Versión | Autoridad ejecutable |
|---|---|---|
| Contrato de datos | `0.1.0` | `configs/project.yaml`, `src/synthfinance/data/schemas.py` |
| Contrato generativo | `2.0.1` | `configs/models/common_contract.yaml` |
| Transforms model-ready | — | `configs/data/panel_transforms.yaml` |
| Ventanas | — | `configs/windows/common.yaml` |
| Constraints | — | `configs/constraints/*.yaml` |
| Downstream | — | `configs/downstream/*.yaml` |
| Splits | — | `configs/splits/default.yaml` |

Precedencia de fuentes de verdad (`docs/START_HERE.md`): **ADR Accepted + configuración/contrato ejecutable** > documentación explicativa activa > historia (`docs/archive/`). Ante una contradicción entre documentos, deténte y pide un cambio común — no lo resuelvas desde una rama individual.

---

## 8. Manual de lectura del repositorio

Ruta de lectura recomendada (idéntica a `docs/START_HERE.md`, ya normativa):

```text
README.md
  -> docs/START_HERE.md
    -> AGENTS.md (normas operativas)
    -> docs/TEAM_HANDOFF.md (instalación, slot, proceso individual)
    -> docs/GENERATOR_INTERFACE.md (contrato 2.0.1)
    -> docs/DECISIONS/0010-common-base-boundary.md (frontera común/individual)
```

Árbol comentado:

| Carpeta | Qué es | ¿Puede modificarla un integrante? |
|---|---|---|
| `configs/` | Contratos ejecutables (YAML) | No (salvo config nueva específica del slot) |
| `src/synthfinance/data/` | Pipeline PIT (calendarios, macro, fundamentales, mercado, panel, transforms, ventanas, benchmark) | No |
| `src/synthfinance/constraints/` | Motor de proyección económica/contable | No |
| `src/synthfinance/models/` | Contrato generativo, registry, checkpoints, seeding, los 4 stubs y `baseline/` | Solo el archivo de su propio slot (`generator_x/`) |
| `src/synthfinance/downstream/` | Dataset downstream, adaptador sintético, trainer, evaluación | No individualmente |
| `tests/` | ~250 tests | Solo tests nuevos específicos del slot propio |
| `docs/` | Documentación normativa + `docs/archive/` (histórico, no normativo) | No (salvo issue/PR común aprobada) |
| `artifacts/` | Runs, checkpoints, reports — ignorado por Git salvo `.gitkeep` | Sí, libremente (local e ignorado) |
| `data/` | Estructura + manifests + muestras pequeñas; datos reales ignorados por Git | No versionar nada nuevo salvo muestra pequeña autorizada |

Un integrante **no necesita leer `docs/archive/`** para implementar su generador — es evidencia histórica de construcción, no fuente normativa.

---

## 9. Instalación reproducible

Con Python 3.11:

```powershell
# Windows
.\scripts\bootstrap.ps1
```
```bash
# Linux/macOS
./scripts/bootstrap.sh
```

Ambos reproducen el setup core de CI:
```bash
python -m pip install --requirement requirements-lock.txt
python -m pip install --no-deps --editable .
```

Validación mínima tras activar `.venv`:
```bash
python -m synthfinance.cli validate-config --json-output
python -m synthfinance.cli doctor --json-output
python -m synthfinance.cli validate-generator-contract
python -m synthfinance.cli validate-downstream-contract --fixture-safe
ruff check .
ruff format --check .
python -m pytest
```

`--fixture-safe` certifica solo estructura, adapter causal, shapes, hashes y sellado de test con datos sintéticos deterministas — no lee artefactos locales ni certifica el dataset real. Para certificar el dataset real materializado: `python -m synthfinance.cli validate-downstream-contract` (sin flag) — falla si faltan sus artefactos, sin fallback automático.

PyTorch CPU es opcional, solo para downstream:
```bash
python -m pip install torch==2.7.1 --index-url https://download.pytorch.org/whl/cpu
```

No usar `pip install -e ".[dev]"` como sustituto del setup normativo (lock + editable `--no-deps`). No ejecutar descargas ni entrenamientos pesados el primer día.

---

## 10. Manual del bundle privado de datos

Git **no** contiene los datos procesados completos (`data/README.md`, `.gitignore`). Solo estructura, manifests y muestras pequeñas están versionados.

**Bundle de Fase-12 (train+validation, sin test)** — debe proveer como mínimo:
- panel transformado y transform state (train-only);
- ventanas generativas civiles (excluyendo las filas `split=test`);
- macro nativo y fundamentales nativos necesarios;
- manifests asociados para lineage;
- `SHA256SUMS` de todo lo anterior;
- un manifest del propio bundle (contenido, commit/hash de config de origen).

**Qué debe quedarse solo con el responsable de integración**: cualquier artefacto con `split=test` y, en general, "artefactos financieros de test" (`docs/TEAM_HANDOFF.md`, `docs/EXPERIMENT_PROTOCOL.md`).

**⚠️ DOCUMENTATION_GAP verificado**: no existe hoy en el repositorio un script o comando que construya automáticamente este bundle para los 4 integrantes. El único precedente de patrón real (bundle + `README.md` + `SHA256SUMS.txt`) es `_write_bundle` en `src/synthfinance/data/fundamentals_pipeline.py` — para un propósito distinto (entrega SEC certificada, no train/validation model-ready). Es tarea pendiente de coordinación humana, no algo que deba improvisarse aquí.

**Verificación de hashes SHA-256 recibidos**:
```powershell
# Windows PowerShell, dentro del directorio del bundle
Get-Content SHA256SUMS.txt | ForEach-Object {
    $hash, $file = $_ -split '\s{2}', 2
    $actual = (Get-FileHash $file -Algorithm SHA256).Hash.ToLower()
    if ($actual -ne $hash) { Write-Output "MISMATCH: $file" } else { Write-Output "OK: $file" }
}
```
```bash
# Linux/macOS
sha256sum -c SHA256SUMS.txt
```

Si el bundle no llega con `SHA256SUMS.txt`, se puede calcular manualmente el hash de un archivo recibido con la utilidad interna del proyecto:
```bash
python -c "from synthfinance.models.checkpoints import file_sha256; from pathlib import Path; print(file_sha256(Path('panel_transformed.parquet')))"
```

Si dos integrantes no pueden demostrar que parten del mismo bundle/hash, sus resultados **no son directamente comparables** (`docs/EXPERIMENT_PROTOCOL.md`).

---

## 11. Asignación de slots

`generator_a`–`generator_d` son slots **técnicamente neutrales**: la base común no les asigna arquitectura ni owner.

| Slot | Owner | Arquitectura | Estado |
|---|---|---|---|
| `generator_a` | Sin asignar | Por decidir | Disponible |
| `generator_b` | Sin asignar | Por decidir | Disponible |
| `generator_c` | Sin asignar | Por decidir | Disponible |
| `generator_d` | Sin asignar | Por decidir | Disponible |

El coordinador humano del equipo asigna cada slot y registra owner/arquitectura en un issue de coordinación o en la primera PR individual. Esta tabla es coordinación humana, **no** un contrato ejecutable — nadie debe autoadjudicarse un slot reservado ni editar el de otro integrante.

**Verificación de preparación de cada slot** (código, no solo doc): los 4 stubs (`src/synthfinance/models/generator_{a,b,c,d}/__init__.py`) son idénticos en estructura (7 líneas), heredan de `GeneratorStub(BaseSyntheticGenerator)`, están registrados en `registry.py` (namespace completamente separado de `reference_registry.py`, que solo acepta `baseline_simple`), y son protegidos automáticamente por los tests contractuales genéricos (`test_model_contract.py`, `test_model_checkpoints.py`, `test_model_seeding.py`) que no dependen de ninguna implementación concreta.

**¿Puede un integrante empezar hoy sin modificar la base común?** **Sí.** La clase del slot ya es importable, está registrada, y hereda genuinamente de `BaseSyntheticGenerator`. No es necesario editar `configs/models/common_contract.yaml` (el registry resuelve la clase dinámicamente vía `class_path`, y el campo `implementation_status` es descriptivo, no un gate ejecutable). El contrato se valida offline sin datos reales (`validate-generator-contract`). El único bloqueo real antes de **entrenar con datos reales** es recibir el bundle privado de datos (§10) — un blocker de coordinación, no de código.

---

## 12. Implementación de un generator slot

### 12.1 Directorio y archivos permitidos

Directorio: `src/synthfinance/models/generator_x/` (sustituir `x` por el slot asignado). Puedes crear módulos nuevos ahí (p. ej. `model.py`, `architecture.py` — el propio `baseline_simple` sigue ese patrón), tests específicos nuevos (no modificar los existentes), configuración nueva propia, documentación de arquitectura/limitaciones, y un run directory local ignorado por Git bajo `artifacts/runs/`.

### 12.2 Qué importar de la base común

```python
from synthfinance.models.base import BaseSyntheticGenerator
from synthfinance.models.contracts import (
    WindowBatch, RawGeneratedBatch, GeneratedBatch, RunContext,
    TrainingResult, GenerationMode, CalendarId,
)
from synthfinance.models.seeding import seed_matrix, derive_sample_seed
from synthfinance.models.checkpoints import (
    create_manifest, write_manifest, load_manifest, CHECKPOINT_MANIFEST_NAME,
)
```

### 12.3 API real (firmas verificadas en `src/synthfinance/models/base.py`)

```python
class BaseSyntheticGenerator(ABC):
    generator_id: str
    contract_version: str

    def fit(self, train_batch, validation_batch, context) -> TrainingResult: ...   # concreto, no override
    def sample_raw(self, conditioning_batch, num_samples, context) -> RawGeneratedBatch: ...  # concreto, no override

    @abstractmethod
    def _fit_impl(self, train_batch, validation_batch, context) -> TrainingResult: ...
    @abstractmethod
    def _sample_raw_impl(self, conditioning_batch, num_samples, context) -> RawGeneratedBatch: ...
    @abstractmethod
    def save(self, checkpoint_dir: Path) -> None: ...
    @classmethod
    @abstractmethod
    def load(cls, checkpoint_dir: Path) -> "BaseSyntheticGenerator": ...
    @abstractmethod
    def get_capabilities(self) -> dict: ...
    @classmethod
    @abstractmethod
    def get_contract_version(cls) -> str: ...
```

**Importante**: `fit()` y `sample_raw()` son métodos **concretos** de la clase base; nunca se sobrescriben directamente. Implementas los hooks `_fit_impl`/`_sample_raw_impl`, y las validaciones de contrato (split train/validation vs test, inmutabilidad del batch, orden/hashes de features, shape `[S,B,T,25]`, `calendar_id==civil_daily`) se ejecutan automáticamente antes y después.

### 12.4 Estructuras principales (dataclasses `frozen=True` en `contracts.py`)

- **`WindowBatch`** (input inmutable): `values [B,T,28] float32`, `observed_mask`/`applicable_mask`/`event_flags [B,T,28] int8`, `staleness [B,T,28] float32`, `timestamps [B,T] datetime64[ns]`, `window_ids`/`ticker`/`sector` (long. B), `split`, `calendar_id`, `mode`, `input_feature_names`/`conditioning_feature_names` (28), `generated_feature_names`/`generated_feature_indices` (25), hashes de schema, `lineage` (uno por fila de batch).
- **`RawGeneratedBatch`** (única salida propia del modelo): `raw_model_values [S,B,T,25] float32`, `sample_seeds [S,B] uint64`, features/hashes heredados del batch, `lineage` (uno por muestra). **No tiene campo `quantiles`** — no se exigen.
- **`GeneratedBatch`** (construida solo por la capa común): `raw_model_values` (model-ready), `raw_original_values`/`projected_original_values [S,B,T,25] float64`, `projected_model_values` (opcional), `projection_metadata`, `constraint_spec_hash`, `transform_state_hash`.
- **`RunContext`**: `run_id`, `generator_id`, `mode`, `calendar_id`, `base_seed`, `split`, `config_hash`, hashes de datos/transform/constraints/schema, `run_dir` (debe ser exactamente `artifacts/runs/<run_id>/models/<generator_id>`), `as_of_timestamp` opcional (tz-aware si se provee).
- **`TrainingResult`**: `status`, `epochs_completed`, `best_epoch`, `train_loss_history`/`validation_loss_history` (tuplas), `warnings`, `checkpoint_relative_path`, `seed`, hashes de split/config/schema, `framework_metadata`, `duration_seconds`.

### 12.5 Masks, modos, seeds, lineage, checkpoints

- **Máscaras**: `observed_mask` (observado vs. carry/relleno), `applicable_mask` (aplicabilidad económica, distinta de missing), `staleness` (días civiles desde última observación válida), `event_flags` (pulsos release/filing). Para mercado: `market_new_observation_flag` distingue "contexto conocido" de "observación nueva ese día exacto" — implementado en `align_market_to_civil`.
- **Modos**: `GenerationMode.CAUSAL="causal_nowcast"` (único válido downstream, rechaza anchors futuros) y `GenerationMode.BRIDGE="bridge_reconstruction"` (solo evaluación retrospectiva, bloqueado downstream con guard verificado tanto en `models/contracts.py` como en `downstream/pipeline.py`).
- **Seeds**: `BASE_SEED=20260731`; `derive_sample_seed(base_seed, generator_id, run_id, split, window_id, sample_index)` serializa JSON canónico y aplica SHA-256, toma los primeros 8 bytes big-endian como `uint64`. Valor de referencia congelado y verificado por test: `11606664252919911254`. `hash()` de Python prohibido.
- **`sample_id`**: no es un campo de dataclass, es el índice de la dimensión `S` del tensor (entero, materializado explícitamente en la capa común de postprocesado y exigido por el adaptador downstream).
- **Lineage**: en `WindowBatch`, una entrada por fila de batch (`B`); en `RawGeneratedBatch`/`GeneratedBatch`, una entrada por muestra (`S`).
- **Checkpoint manifest**: `CheckpointManifest` (Pydantic) exige `contract_version`, `generator_id`, `implementation_version`, `framework`, 5+ hashes SHA-256, `seed`, `mode`, `calendar_id`, `created_at` (tz-aware), `payload_files`. `PayloadFile.safe_payload` rechaza rutas absolutas, traversal (`..`) y extensiones `.pkl`/`.pickle` — **aquí se prohíbe pickle arbitrario**. `load_manifest` re-verifica hash/tamaño contra disco y rechaza incompatibilidad de `generator_id`/`contract_version`/hashes de schema.

### 12.6 Raw vs. projected — quién aplica la proyección

**El modelo solo produce `RawGeneratedBatch`** (valores model-ready, sin invertir transforms ni aplicar constraints). Solo la función común `finalize_generated_batch` (invocada por `postprocess_generated_batch`, en `models/postprocessing.py`, fuera del slot) invierte transforms, llama a `project()` y construye `GeneratedBatch`. Ningún método de `BaseSyntheticGenerator`/`GeneratorStub` invoca `project()` — un slot nunca debe aplicar constraints por su cuenta.

### 12.7 Pseudocódigo ilustrativo (basado en la API real)

> Ejemplo estrictamente ilustrativo de cómo encajar en la API real, no una arquitectura recomendada. Comparado contra `src/synthfinance/models/baseline/model.py` (implementación real de referencia).

```python
# src/synthfinance/models/generator_a/model.py  (archivo NUEVO, dentro del directorio permitido)
from __future__ import annotations
from pathlib import Path
from typing import Any

import numpy as np

from synthfinance.models.base import BaseSyntheticGenerator
from synthfinance.models.contracts import RawGeneratedBatch, RunContext, TrainingResult, WindowBatch
from synthfinance.models.seeding import seed_matrix
from synthfinance.models.checkpoints import create_manifest, write_manifest, load_manifest


class GeneratorA(BaseSyntheticGenerator):
    generator_id = "generator_a"
    contract_version = "2.0.1"

    def __init__(self) -> None:
        self._params: dict[str, Any] | None = None
        self._last_context: RunContext | None = None

    @classmethod
    def get_contract_version(cls) -> str:
        return cls.contract_version

    def get_capabilities(self) -> dict[str, Any]:
        return {
            "implementation_status": "implemented",
            "supported_modes": ["causal_nowcast"],
            "supported_calendars": ["civil_daily"],
            "framework": "numpy",
        }

    def _fit_impl(self, train_batch: WindowBatch, validation_batch, context: RunContext) -> TrainingResult:
        generated = train_batch.values[:, :, train_batch.generated_feature_indices]
        self._params = {"mean": generated.mean(axis=(0, 1))}
        self._last_context = context
        return TrainingResult(
            status="completed", epochs_completed=1, best_epoch=0,
            train_loss_history=(0.0,),
            validation_loss_history=(0.0,) if validation_batch is not None else (),
            warnings=(), checkpoint_relative_path=Path("checkpoints/best"),
            seed=context.base_seed,
            train_split_hash=train_batch.content_hash(),
            validation_split_hash=(validation_batch.content_hash() if validation_batch is not None else "0" * 64),
            config_hash=context.config_hash,
            input_feature_schema_hash=context.input_feature_schema_hash,
            generated_feature_schema_hash=context.generated_feature_schema_hash,
            framework_metadata={"framework": "numpy", "method": "example_only"},
            duration_seconds=0.0,
        )

    def _sample_raw_impl(self, conditioning_batch: WindowBatch, num_samples: int, context: RunContext) -> RawGeneratedBatch:
        if self._params is None:
            raise ValueError("fit must run before sample_raw")
        batch, steps, _ = conditioning_batch.shape
        seeds = seed_matrix(
            base_seed=context.base_seed, generator_id=self.generator_id, run_id=context.run_id,
            split=conditioning_batch.split, window_ids=conditioning_batch.window_ids, num_samples=num_samples,
        )
        output = np.zeros((num_samples, batch, steps, 25), dtype="float32")
        for s in range(num_samples):
            for b in range(batch):
                rng = np.random.Generator(np.random.PCG64(int(seeds[s, b])))
                output[s, b] = self._params["mean"] + rng.normal(0.0, 0.01, size=(steps, 25))
        return RawGeneratedBatch(
            generator_id=self.generator_id, run_id=context.run_id,
            raw_model_values=output, sample_seeds=seeds,
            input_feature_names=conditioning_batch.input_feature_names,
            conditioning_feature_names=conditioning_batch.conditioning_feature_names,
            generated_feature_names=conditioning_batch.generated_feature_names,
            input_feature_schema_hash=conditioning_batch.input_feature_schema_hash,
            generated_feature_schema_hash=conditioning_batch.generated_feature_schema_hash,
            generated_feature_indices=conditioning_batch.generated_feature_indices,
            input_feature_calendar_ids=conditioning_batch.input_feature_calendar_ids,
            timestamps=conditioning_batch.timestamps, window_ids=conditioning_batch.window_ids,
            mode=conditioning_batch.mode, calendar_id=conditioning_batch.calendar_id,
            source_manifest_hash=conditioning_batch.source_manifest_hash,
            lineage=tuple({"method": "generator_a_example"} for _ in range(num_samples)),
        )

    def save(self, checkpoint_dir: Path) -> None:
        if self._params is None or self._last_context is None:
            raise ValueError("fit must complete before save")
        checkpoint_dir.mkdir(parents=True, exist_ok=True)
        payload = checkpoint_dir / "parameters.npz"
        np.savez(payload, mean=self._params["mean"])
        context = self._last_context
        manifest = create_manifest(
            checkpoint_dir=checkpoint_dir, payload_paths=(payload,),
            metadata={
                "contract_version": self.contract_version, "generator_id": self.generator_id,
                "implementation_version": "0.0.1-example", "framework": "numpy",
                "framework_version": np.__version__, "config_hash": context.config_hash,
                "input_feature_schema_hash": context.input_feature_schema_hash,
                "generated_feature_schema_hash": context.generated_feature_schema_hash,
                "transform_state_hash": context.transform_state_hash,
                "constraint_registry_hash": context.constraint_registry_hash,
                "train_split_hash": "0" * 64, "validation_split_hash": "0" * 64,
                "seed": context.base_seed, "mode": context.mode, "calendar_id": context.calendar_id,
            },
        )
        write_manifest(checkpoint_dir, manifest)

    @classmethod
    def load(cls, checkpoint_dir: Path) -> "GeneratorA":
        load_manifest(checkpoint_dir, expected_generator_id=cls.generator_id, expected_contract_version=cls.contract_version)
        instance = cls()
        with np.load(checkpoint_dir / "parameters.npz") as payload:
            instance._params = {"mean": payload["mean"]}
        return instance
```

---

## 13. Outputs individuales mínimos

Por cada modelo (checklist para entregar a integración):

- arquitectura y justificación (documento propio);
- hiperparámetros y seed;
- commit SHA del punto de partida (`v0.1.0-common-base` o posterior autorizado);
- config snapshot (`config_snapshot.json`, generado automáticamente);
- curvas de loss train/validation (`TrainingResult`);
- criterio de convergencia/early stopping (documentado por el integrante);
- checkpoint + `checkpoint_manifest.json` (hashes, framework, versiones);
- tiempo de entrenamiento, recursos (CPU/GPU/RAM si relevante), nº de parámetros;
- muestras `raw_model_values` y `GeneratedBatch` projected, con `sample_id`;
- quality report de constraints (warnings, violaciones, coste de proyección);
- verificación save/load (reproducibilidad exacta dentro de tolerancia contractual);
- outputs `causal_nowcast` con lineage completo (seed derivada, run_id, modo, calendario);
- limitaciones conocidas del modelo propio.

**Separación explícita**: "métricas del generador" (calidad de reconstrucción, estabilidad, warnings de constraints) son evidencia de Fase 12. "Utilidad downstream" (RMSE/Spearman del probe sobre datos sintéticos) solo se calcula en Fase 13, con el pipeline común, nunca antes de que los generadores estén disponibles.

---

## 14. Git / GitHub

**Punto de partida obligatorio**:
```bash
git fetch --tags origin
git switch develop
git pull --ff-only origin develop
git switch --create model/generator-a v0.1.0-common-base   # sustituir 'a' por el slot asignado
```

**Ramas válidas**: `docs/*` (documentación/gobierno), `fix/*` (correcciones acotadas), `model/generator-a`…`model/generator-d` (implementación individual desde el tag/commit aprobado), ramas dedicadas acordadas por el equipo para cambios comunes. Nunca modificar `develop` directamente ni reutilizar ramas cerradas.

**Re-sincronización ante una corrección común excepcional**: el repositorio no prescribe literalmente `rebase` vs `merge`; el estilo documentado usa `--ff-only` sobre `develop`, lo que sugiere historial lineal. Patrón coherente:
```bash
git fetch --tags origin
git rebase v0.1.0-common-base    # o el commit/tag de la corrección aprobada
```
seguido de reejecutar `pytest`, `validate-generator-contract`, `validate-downstream-contract --fixture-safe`.

**Proceso de PR**:
1. Actualizar la rama desde el punto común autorizado.
2. Ejecutar: `python -m pytest`, `python -m synthfinance.cli validate-downstream-contract --fixture-safe`, `ruff check .`, `ruff format --check .`, `pre-commit run --all-files`, `git diff --check`.
3. Revisar diff, secretos, datos y rutas.
4. Documentar arquitectura, recursos, seeds, ratios y limitaciones.
5. Abrir PR contra la rama de integración acordada.
6. Solicitar revisión; **no hacer merge propio sin política del equipo**.

La descripción de PR debe incluir alcance, exclusiones, contratos afectados, evidencia de tests, riesgos PIT/leakage, seeds y outputs, y confirmar que `test` permanece `sealed_not_evaluated`.

**CI**: dos jobs (`common-base`, `downstream-extra`) en matriz `ubuntu-latest`/`windows-latest`, disparados en `push`/`pull_request` contra `develop`/`main`.

**Evitar conflictos entre slots**: cada slot vive en su propio directorio; ningún archivo común necesita edición para implementar un generador. En la práctica, los 4 integrantes no deberían generar conflictos de merge entre sí, salvo que dos personas necesiten un cambio común simultáneo (en cuyo caso: issue + PR separada).

---

## 15. Fase 13 — Integración común

1. Aceptar outputs normalizados de `baseline_simple` + los 4 slots (schema, hashes, `sample_id`, checkpoint manifest).
2. Verificar contratos/checkpoints/hashes (rechazar cualquier output que no cumpla el contrato 2.0.1 vigente).
3. Generar muestras comparables (mismas fechas; `sample_id` semántico compartido cuando sea posible).
4. Aplicar postprocessing/constraints comunes (ya implementados, reutilizables sin cambios).
5. Construir los 4 ratios de mezcla (Control 100/0, Mix 25 75/25, Mix 50 50/50, Mix 75 25/75; 0/100 opcional), manteniendo cardinalidad total constante.
6. Entrenar la misma arquitectura downstream (roles ya seleccionados: `train_mean`/`volatility_persistence`/TCN) sobre cada dataset y cada tarea.
7. Evaluar siempre sobre validation real.
8. Construir tablas y figuras comparativas.
9. Congelar decisiones.
10. Solo entonces, con autorización conjunta explícita, valorar una evaluación final de test (una sola vez).

**Código común ya existente**: adaptador sintético downstream, guard de test sellado, schema de 156 canales, roles seleccionados, capa de constraints/proyección.
**Código de integración pendiente de escribir** (no existe hoy): el *builder* de mixes multi-generador y el pipeline de tablas/figuras comparativas de Fase 13 — trabajo explícitamente fuera de la base común (ADR 0010).

---

## 16. Entrega final (Fases 14-15)

**Fase 14 — integración end-to-end**: validar que los 4 outputs individuales son ejecutables de extremo a extremo desde sus configs/checkpoints, compatibles entre sí (mismo schema, mismos hashes de contrato), que respetan `causal_nowcast` y que no hay contaminación cruzada entre generadores ni splits. La autorización de evaluación final de test requiere decisión explícita y conjunta.

**Fase 15 — release**: README con resultados (no con historia de PRs), tablas/figuras reproducibles desde código, PDF/presentación, versión final del repositorio. **No confundir** `v0.1.0-common-base` (freeze de infraestructura, ya alcanzado) con la release final académica (todavía no iniciada).

### Plan de trabajo por dependencias (sin fechas inventadas)

```text
A. Asignación de slots                                    [bloquea B]
B. Implementación individual (4 en paralelo)               [bloquea C,D]
C. Smoke tests de cada slot (contract tests comunes)       [bloquea D]
D. Entrenamiento/tuning en train/validation (4 en paralelo)[bloquea E]
E. Generación sintética causal (por slot)                  [bloquea F]
F. Entrega de outputs individuales                         [bloquea G]
G. Integración: aceptar outputs, verificar contratos       [bloquea H]
H. Construcción de mixes (Control/25/50/75)                [bloquea I]
I. Entrenamiento downstream común                          [bloquea J]
J. Figuras/tablas comparativas                              [bloquea K,L]
K. Test final (solo si se autoriza conjuntamente)           [paralelo a L]
L. README final                                             [bloquea N]
M. PDF                                                       [bloquea N]
N. Ensayo de presentación (5 min)
```

Paralelizable: B-C-D-E dentro de cada slot (directorios distintos, sin colisión); L y M en paralelo a K. Bloqueante: G no empieza hasta que los outputs estén disponibles (o el equipo decida avanzar con un subconjunto); K depende de decisión humana explícita.

### Narrativa sugerida para la presentación de 5 minutos

1. Problema: ¿aporta valor una representación diaria sintética de macro/fundamentales frente a la representación nativa, para predecir volatilidad/retorno a 20 sesiones?
2. Metodología y datos: PIT estricto, 12 empresas, 15 macro, 10 fundamentales, dos calendarios, contrato 2.0.1.
3. Generadores: los 3-4 avanzados + `baseline_simple`, una frase de arquitectura cada uno.
4. Diseño experimental: grid Control/25/50/75, downstream común, tres roles fijados antes de ver sintético.
5. Resultados: curvas de loss, comparación de generadores frente a controles, utility deltas por ratio.
6. Conclusión: qué generador (si alguno) mejora la utilidad downstream, con qué limitaciones.

Gráficos probablemente más informativos (a construir en Fase 13, no existen todavía): curvas de loss por generador; tabla comparativa de métricas downstream por ratio y generador con los tres roles de referencia; una trayectoria sintética ejemplo superpuesta a sus anchors oficiales; `utility_delta` por generador y tarea; tabla de limitaciones/warnings por generador.

---

## 17. Checklist individual (primer día)

- [ ] Leer README, `AGENTS.md`, `docs/TEAM_HANDOFF.md`, `docs/GENERATOR_INTERFACE.md`, ADR 0010.
- [ ] Confirmar el slot asignado y que los otros tres siguen intactos.
- [ ] Crear entorno Python 3.11 e instalación editable (`scripts/bootstrap.*`).
- [ ] Ejecutar `doctor` y validadores contractuales (`validate-config`, `validate-generator-contract`, `validate-downstream-contract --fixture-safe`).
- [ ] Ejecutar la suite completa sin datos locales ni GPU (`pytest`).
- [ ] Crear rama `model/generator-x` desde `v0.1.0-common-base`.
- [ ] Importar el stub y leer sus tests de contrato genéricos.
- [ ] Definir por escrito arquitectura, framework y límites, sin editar contratos.
- [ ] Confirmar que `test` sigue sellado.
- [ ] Verificar SHA-256 del bundle privado recibido antes de entrenar.
- [ ] Acordar la primera PR pequeña del modelo.

Si cualquiera de estos pasos requiere cambiar la base común, detente y abre un issue antes de programar.

## 18. Checklist del equipo (antes de Fase 13)

- [ ] Los 4 slots (o al menos 3 + `baseline_simple`) tienen outputs mínimos completos (§13).
- [ ] Bundle privado distribuido y verificado por SHA-256 a los 4 integrantes.
- [ ] `baseline_manifest.json`/`baseline_quality.json` regenerados bajo contrato 2.0.1 antes de usarse como referencia comparativa.
- [ ] Merge policy de PR acordada explícitamente (revisores, checks).
- [ ] Builder de mixes multi-generador y pipeline de tablas/figuras de Fase 13 implementados (no existen en la base común, hay que escribirlos).
- [ ] Decisión conjunta explícita registrada antes de cualquier evaluación de test.
- [ ] README final, PDF y ensayo de presentación planificados con antelación suficiente.

---

## 19. Glosario técnico

| Término | Significado |
|---|---|
| PIT (point-in-time) | Disciplina de solo usar información disponible en el momento de la decisión (`available_at_ts <= decision_timestamp`) |
| `available_at_ts` | Instante en que una observación pudo legalmente entrar en una decisión |
| `decision_timestamp` | Instante de la decisión (cierre XNYS + 1s para mercado) |
| `period_end` | Fecha que describe el periodo económico de una cifra — nunca es su disponibilidad |
| `release_aware_latest_vintage` | Política macro: respeta disponibilidad, pero no reconstruye first-release vintages completos; no es PIT histórico estricto |
| Embargo | 20 sesiones excluidas al inicio de validation/test para evitar contaminación de frontera |
| `civil_daily` | Rejilla de todos los días naturales; nombre contractual activo (alias legacy: `calendar_day`) |
| `XNYS` | Calendario de sesiones bursátiles NYSE (alias humano/legacy: `NYSE`) |
| `stock_endpoint` | Constraint: nivel en un instante con anchor puntual |
| `reference_value` | Constraint: nivel/estado de referencia, no una suma |
| `flow_sum` | Constraint: contribuciones diarias que suman un agregado oficial de periodo |
| `flow_average` | Constraint: niveles diarios cuyo promedio cierra contra un agregado oficial |
| `causal_nowcast` | Modo generativo: solo anchors conocidos hasta el as-of; único modo válido downstream |
| `bridge_reconstruction` | Modo generativo: usa ambos extremos conocidos; solo evaluación retrospectiva, prohibido downstream |
| `WindowBatch` | Input inmutable `[B,T,28]` del contrato generativo |
| `RawGeneratedBatch` | Única salida propia del modelo `[S,B,T,25]`, en espacio model-ready |
| `GeneratedBatch` | Salida de la capa común: raw + projected, model-ready + unidades originales |
| `conditioning_observed_mask` | Señal de contexto conocido (incluye carry) |
| `market_new_observation_flag` | Señal de observación de mercado nueva ese día exacto (2.0.1) |
| `sealed_not_evaluated` | Estado del split test: sin acceso a valores/labels/predicciones/decisiones |
| `sample_id` | Índice de la dimensión de muestras `S` de un batch generado |
| `utility_probe` | Modelo downstream feature-dependent (TCN) usado para medir sensibilidad/utilidad del bloque sintético |
| `unconditional_control` | Control downstream que no usa ningún feature (`train_mean`) |
| `economic_control` | Control downstream con lógica económica simple no entrenable (`volatility_persistence`) |
| `utility_delta` | `metric(synthetic) - metric(original)`, definido pero aún no calculado con datos sintéticos completos |

---

## 20. FAQ / errores comunes

**¿Puedo empezar a implementar mi generador sin el bundle de datos?** Sí — puedes escribir la clase, validarla contra fixtures offline (`validate-generator-contract`) y ejecutar los tests contractuales sin datos reales. Solo necesitas el bundle para entrenar de verdad.

**¿Por qué mi checkpoint no carga si lo guardé con una versión anterior del contrato?** Los checkpoints declarando `contract_version=2.0.0` se rechazan explícitamente bajo runtime 2.0.1 (sin migración implícita) — es intencional, no un bug. Regenera el checkpoint bajo 2.0.1.

**¿Puedo usar `bridge_reconstruction` si mi arquitectura funciona mejor así?** No para downstream — el guard lo rechaza en dos capas independientes (`models/contracts.py` y `downstream/pipeline.py`). Puedes usar bridge solo para diagnóstico/evaluación retrospectiva de tu propio generador.

**¿Por qué mi `WindowBatch` falla con "hash mismatch" si solo añadí una feature nueva?** El orden y composición de las 28/25 features está congelado por hash (ADR 0007); no se puede añadir, quitar ni reordenar features desde un slot individual. Si crees que hace falta un cambio común, abre un issue.

**¿Puedo entrenar con `train+validation` juntos para tener más datos?** No — `fit()` valida que `train_batch.split is TRAIN` y rechaza mezclar; `validation_batch` es un argumento separado, opcional, usado solo para selección/early stopping, nunca fusionado con train.

**¿Qué significa que el baseline tenga NLL "en el borde de la rejilla"?** El multiplicador de ruido calibrado (4.0) es el mejor de una rejilla que se amplió una única vez, no un óptimo interior demostrado — está documentado como limitación conocida, no se debe reabrir la calibración sin una nueva ADR.

**¿Los 4 slots tienen que usar el mismo framework?** No — ADR 0010 confirma explícitamente que la base no presupone que los cuatro métodos compartan framework ni arquitectura.

**¿Tengo que implementar los 4 slots yo mismo si algún compañero se retrasa?** No — el mínimo académico verificable en el repositorio es 3 generadores avanzados + baseline simple; el cuarto slot es una extensión voluntaria del equipo, no un requisito rígido.

**¿Puedo tocar `docs/archive/`?** No hace falta ni se recomienda — es evidencia histórica no normativa; toda la información operativa que necesitas está en los documentos activos (`START_HERE.md` y lo que enlaza).

**¿Qué hago si dos documentos se contradicen?** Detente y pide un cambio común. La precedencia es: ADR Accepted + configuración/contrato ejecutable > documentación explicativa activa > `docs/archive/`.
