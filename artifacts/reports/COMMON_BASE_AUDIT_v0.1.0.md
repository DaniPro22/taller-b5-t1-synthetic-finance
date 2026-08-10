# Auditoría de la base común — `v0.1.0-common-base`

- Repositorio: `taller-b5-t1-synthetic-finance`
- Auditor: sesión Claude Code, modo READ-ONLY estricto (ningún archivo del repositorio fue modificado, descargado o comiteado durante esta auditoría; `test` no se leyó en ningún valor/label)
- Alcance: Fases 0–11 (base común) más preparación para Fase 12 (trabajo individual)

---

## 1. Identidad del snapshot auditado

Verificado directamente con `git` y con los validadores CLI del propio proyecto (no se asumió ningún dato del prompt de auditoría sin confirmarlo):

| Campo | Valor verificado | Comando |
|---|---|---|
| `git status --short` | vacío (árbol limpio) | `git status --short` |
| Rama actual | `develop` | `git branch --show-current` |
| `HEAD` | `065c9423c9f8a2a2c327525537883b53226e9e72` | `git rev-parse HEAD` |
| Tag `v0.1.0-common-base` | apunta exactamente a `065c9423…` | `git rev-list -n 1 v0.1.0-common-base` |
| Relación con origin | `develop` sincronizada con `origin/develop` | `git log --oneline --decorate -20` |
| Último merge visible | PR #20 `fix/downstream-fixture-safe-validation` → `develop` | `git log` |
| Python | 3.11.9 | `.venv/Scripts/python --version` |
| Tests recolectados | **250** | `pytest --collect-only -q` |
| Tests ejecutados | **250 passed, 0 failed, 0 skipped**, 13.6–17.4 s | `pytest -q` |
| Comandos CLI | 16 (`python -m synthfinance.cli --help`) | ver §2 |
| Módulos Python (`src/`) | 68 archivos `.py` (incluye `downstream/`, ya tracked) | `git ls-files src` |
| Archivos de test | 48 (`tests/*.py`) | `git ls-files tests` |
| Docs normativos | 27 en `docs/` + 3 en `docs/archive/` (no normativos) | `git ls-files docs` |
| Configs | 18 YAML en `configs/` | `git ls-files configs` |

**El snapshot auditado coincide exactamente con el punto congelado**: HEAD == tag == estado de `develop`. No hay divergencia entre "snapshot congelado" y "cambios posteriores" que deba separarse — todo lo auditado pertenece a `v0.1.0-common-base`.

### Discrepancias frente al contexto de partida del prompt de auditoría

El prompt de auditoría asumía un estado de referencia que se ha verificado **coincide** con la realidad actual en los puntos centrales (tag, commit, contrato 2.0.1, sealed test, Fases 0–11 completadas), con dos matices menores detectados y confirmados:

- El generator contract cambió de `2.0.0` a `2.0.1` **durante** el propio cierre de la Fase 9/10 (remediación pre-release del carry XNYS→`civil_daily`, ADR 0010) — el prompt ya asumía correctamente `2.0.1` como vigente, y así se confirma.
- Dos artefactos JSON **locales** (`data/processed/models/baseline/baseline_manifest.json` y `baseline_quality.json`) siguen declarando `"contract_version": "2.0.0"` porque no se han regenerado tras la remediación — esto ya está reconocido explícitamente como deuda no bloqueante en `docs/DATASET_REGISTRY.md` ("Regenerar localmente bajo 2.0.1 antes del freeze cuando corresponda; no migrar checkpoint"). Ver §3.

---

## 2. Auditoría técnica

### 2.1 Validadores ejecutados

| Comando | Resultado |
|---|---|
| `python -m pytest -q` | **250 passed** |
| `python -m synthfinance.cli doctor` | `warn (0 errors, 5 warnings)`: dependencias core todas `PASS`; warnings solo por `duckdb`/`matplotlib` no instalados (opcionales, fases posteriores), `project_data_root`/`artifact_root` no configurados (opcional), GPU no disponible (CPU soportado) |
| `python -m synthfinance.cli validate-config` | `status: valid`, `config_hash: c78d835030b5a426e1e5d4151e64f1be48d68ec9e4aa3c68068ceebd51654257` |
| `python -m synthfinance.cli validate-generator-contract` | `status: CERTIFIED`, `contract_version: 2.0.1`, `batch_shape: [2,3,28]`, `generated_shape: [2,2,3,25]`, hashes input/generated coinciden con los declarados |
| `python -m synthfinance.cli validate-downstream-contract --fixture-safe` | `status: FIXTURE_CONTRACT_CERTIFIED`, `test_status: sealed_not_evaluated`, `downstream_channels: 156`, `causal_nowcast_accepted: true`, `bridge_reconstruction_rejected: true`, `market_absent_from_generated: true` |
| `python -m ruff check .` | `All checks passed!` |
| `python -m ruff format --check .` | `115 files already formatted` |
| `python -m pip check` | `No broken requirements found.` |

`pre-commit run --all-files` **no se ejecutó** deliberadamente: su hook `ruff-check` invoca `--fix`, que mutaría archivos versionados — incompatible con el modo read-only exigido. Se ejecutaron los equivalentes de solo lectura (`ruff check .`, `ruff format --check .`), ambos limpios, cubriendo el mismo resultado sin riesgo de escritura.

### 2.2 Comandos CLI (16, confirmados con `--help`)

Fase 0–7 (ya ejecutados y certificados, no requeridos para Fase 12): `validate-config`, `doctor`, `build-calendars`, `build-macro-mvp`, `build-fundamentals-pilot`, `build-market-targets`, `build-original-panel`, `build-common-windows`, `build-masked-benchmark`.
Fase 8–11 (relevantes para validar el punto de partida de Fase 12): `validate-constraints`, `validate-generator-contract`, `build-simple-baseline`, `build-downstream-dataset`, `select-downstream-models`, `validate-downstream-contract`, `audit-downstream-utility`.

### 2.3 Inventario de módulos

`src/synthfinance/` contiene 7 subpaquetes: `data/` (pipeline PIT, 19 módulos), `constraints/` (5 módulos), `models/` (contrato generativo + 4 stubs + `baseline/`, 13 módulos), `downstream/` (8 módulos, ya trackeados en Git). No se encontraron módulos huérfanos (sin imports) ni comandos CLI documentados que no existan en el código, ni comandos existentes sin documentar en `docs/START_HERE.md`/`TEAM_HANDOFF.md`.

---

## 3. Tabla de blockers y warnings

Clasificación exigida: `BLOCKER_BEFORE_INDIVIDUAL_WORK`, `WARNING_NON_BLOCKING`, `DOCUMENTATION_GAP`, `OPTIONAL_IMPROVEMENT_DO_NOT_IMPLEMENT_NOW`.

| # | Hallazgo | Evidencia | Clasificación |
|---|---|---|---|
| 1 | `data/processed/models/baseline/baseline_manifest.json` y `baseline_quality.json` (locales, ignorados por Git) siguen declarando `contract_version: "2.0.0"`, no regenerados tras la remediación 2.0.1 | Lectura directa de ambos JSON; reconocido en `docs/DATASET_REGISTRY.md` fila "Quality baseline": *"Regenerar localmente bajo 2.0.1 antes del freeze cuando corresponda; no migrar checkpoint"* | **WARNING_NON_BLOCKING** — el config/código real (`configs/models/baseline.yaml`) y el checkpoint loader ya operan bajo 2.0.1; solo dos JSON de metadata local, no versionados, quedan desactualizados |
| 2 | `configs/project.yaml` declara `seed: 42` (genérico de proyecto) distinto del `base_seed: 20260731` del contrato generativo, sin distinción documental explícita entre ambos | `configs/project.yaml:3`; `configs/models/common_contract.yaml` | **DOCUMENTATION_GAP** — verificado por grep que ningún pipeline de modelos usa `project.yaml.seed` para derivar seeds de generación; no afecta reproducibilidad |
| 3 | ADR 0002 permanece formalmente `Proposed` (nunca se marcó `Superseded`/`Rejected` en su campo de estado), aunque ADR 0010 y el índice de decisiones aclaran narrativamente que fue reemplazada por ADR 0003 | `docs/DECISIONS/0002-macro-mvp-blocked-series.md:3`; `docs/DECISIONS/README.md` fila 0002 | **DOCUMENTATION_GAP** cosmético; ya reconocido como deuda no bloqueante en `docs/archive/PIPELINE_VALIDATION_HISTORY.md` |
| 4 | Soporte `strict_historical_vintages`/`macro_observations_pit` (PIT macro histórico completo) implementado y testeado pero no es output obligatorio del taller | `docs/DATA_CONTRACTS.md`; código en `macro_ingest.py`/`macro_normalize.py` | **OPTIONAL_IMPROVEMENT_DO_NOT_IMPLEMENT_NOW** — capacidad válida para un TFM futuro, explícitamente fuera de alcance del taller (ADR 0003) |
| 5 | No existe en el repositorio un script/comando formal que construya el "bundle privado" de datos train/validation para los 4 integrantes (panel model-ready, ventanas civiles sin test, transform state, macro/fundamentales nativos, `SHA256SUMS`, manifest) | Búsqueda exhaustiva en `scripts/` (solo `bootstrap.ps1`/`.sh`) y en `src/synthfinance/`; el único precedente de patrón bundle+`SHA256SUMS.txt` real es `_write_bundle` en `fundamentals_pipeline.py:461-489`, para un propósito distinto (entrega SEC→base común, no train/validation→integrantes) | **DOCUMENTATION_GAP** — proceso de coordinación humana pendiente de formalizar antes de distribuir datos a los 4 integrantes; no se debe improvisar un script desde una auditoría read-only |
| 6 | Merge policy de GitHub (revisores mínimos, checks obligatorios de branch protection) no está documentada en el repositorio, solo la norma textual "no hacer merge propio sin política del equipo" | `docs/TEAM_HANDOFF.md:211` | **DOCUMENTATION_GAP** — coordinación humana externa al repo, no verificable en código |
| 7 | CI ejecuta 4 jobs por push (`common-base` × 2 SO + `downstream-extra` × 2 SO); nivel de duplicación cross-platform superior al estrictamente necesario para una entrega académica | `.github/workflows/ci.yml` | **OPTIONAL_IMPROVEMENT_DO_NOT_IMPLEMENT_NOW** — justificado porque el equipo usa realmente Windows y Linux (`bootstrap.ps1`/`.sh` ambos existen); no tocar sin necesidad demostrada |

**No se encontró ningún `BLOCKER_BEFORE_INDIVIDUAL_WORK`.** Los siete puntos anteriores son deuda documental o de coordinación humana, ninguno impide técnica o metodológicamente que los cuatro integrantes empiecen a implementar sus generadores desde `v0.1.0-common-base` hoy mismo.

---

## 4. Auditoría de contratos

### 4.1 Contrato generativo 2.0.1

Verificado en código, no solo en documentación (evidencia línea a línea, confirmada independientemente por el agente de auditoría de fases y por verificación directa propia):

- `WindowBatch`: `[B,T,28]` — 15 macro + 10 fundamentales + 3 retornos de mercado (conditioning-only). Hash congelado: `393c3eac8b7955887b2429d6e486c9d13251273df5ddb84a33bd1d67aecdd59f`.
- `RawGeneratedBatch`/`GeneratedBatch`: `[S,B,T,25]` — solo 15 macro + 10 fundamentales. Hash congelado: `8750c1bae3cb9a33d2fddbb5cd5db1f1198bee6fdf033183417764483f1478d6`.
- Ambos hashes verificados por `validate-generator-contract` en ejecución real (§2.1) y por `tests/test_model_contract.py` (8 tests).
- Los 3 retornos de mercado **nunca** aparecen en `generated_feature_names` (`contracts.py`, validado en `__post_init__` de `WindowBatch` y `RawGeneratedBatch`, que rechazan cualquier nombre `market_*` en la lista generada) ni en los registries de constraints (`configs/constraints/macro.yaml` tiene exactamente 15 entradas, `fundamentals.yaml` exactamente 10 — cero de mercado).
- Checkpoints `contract_version=2.0.0` son **rechazados explícitamente** bajo runtime 2.0.1 (`checkpoints.py:load_manifest`, comparación exacta que lanza `CheckpointError` en incompatibilidad; sin migración implícita) — confirmado en código, no solo en ADR.
- Cambio observable 2.0.0→2.0.1: exclusivamente la semántica del carry XNYS→`civil_daily` (`conditioning_observed_mask` vs. `market_new_observation_flag` como señales separadas; un missing no avanza el carry; el valor neutral previo a la primera observación no se marca conocido) — verificado en `civil_materialization.py` y `configs/models/common_contract.yaml`. `F_input`, `F_generated`, feature order y ambos hashes de schema permanecen invariantes.

### 4.2 Cuatro slots neutrales

Los 4 stubs (`generator_a`–`generator_d`) son idénticos en estructura: 7-8 líneas cada uno, heredan de `GeneratorStub(BaseSyntheticGenerator)`, sin arquitectura ni lógica propia más allá de `NotImplementedError` informativo. Registrados en `registry.py` (`EXPECTED_GENERATOR_IDS`, patrón `^generator_[a-d]$` forzado), namespace **completamente separado** de `reference_registry.py` (que solo acepta `"baseline_simple"`). Confirmado por `tests/test_generator_stubs.py` (8 tests) y `tests/test_model_registry.py` (4 tests).

### 4.3 Constraints (Fase 8)

25/25 variables (15 macro + 10 fundamentales) con política explícita (`stock_endpoint`/`reference_value`/`flow_sum`/`flow_average`), sin sustituciones, sin variables sin mapping. `causal_nowcast` rechaza como excepción dura (no warning silencioso) cualquier anchor con `available_at_ts > as_of_timestamp` — verificado en `constraints/projection.py` y reforzado en `models/contracts.py` (`assert_causal_anchors`). `bridge_reconstruction` bloqueado para downstream por guard explícito, reforzado además en el adaptador sintético real (`downstream/pipeline.py`: `if metadata.get("mode") != "causal_nowcast": raise DownstreamContractError(...)`). `implied_liabilities` es estrictamente diagnóstico: nunca modifica `assets`/`equity`, nunca se convierte en constraint obligatorio ni en feature.

### 4.4 Downstream (Fase 11)

Schema de 156 canales (28 model-ready + 103 máscaras/staleness/event-flags + 25 `generated_mask`), hash semántico `713bcfb0…690`. Guard central de test sellado (`SplitAccessGuard`, `authorized_test_evaluation=False` hardcodeado en `build_downstream_dataset`) verificado en código con doble capa: valida tanto la petición (`validate_requested`) como las filas realmente materializadas (`validate_materialized`), de forma que ni siquiera una fuga posterior a la lectura pasaría desapercibida. `storage.py` añade una tercera capa: rechaza escribir cualquier frame que contenga `split=="test"`.

---

## 5. Auditoría PIT y leakage

Invariante central verificado en código en las 12 fases: `source_available_at_ts <= decision_timestamp`. Puntos verificados con evidencia directa (no solo lectura de docs):

- `pit.py` rechaza explícitamente `date`, `period_end`, `reference_date`, `reference_end` como columnas de disponibilidad (`FORBIDDEN_AVAILABILITY_COLUMNS`), probado con casos realistas de festivos NYSE reales, DST, timestamps naive rechazados y empates ambiguos rechazados (no resueltos por orden accidental de filas).
- Embargo de 20 sesiones sin off-by-one: `embargo_session_dates` toma exactamente `partition_sessions[:20]`.
- Selección fundamental: un restatement tardío de un periodo antiguo actualiza solo su propia entrada en `best_by_period`; `max(best_by_period)` (por `period_end`) sigue devolviendo el periodo fiscal más reciente ya conocido — verificado con secuencia de test explícita `[10.0, 20.0, 20.0, 21.0]`.
- Targets (RV20, retorno 20d): horizonte exacto `t+1..t+20`, sin off-by-one, verificado con índices explícitos en tests; cruce de frontera de split detectado y marcado inválido; sin forward-fill oculto.
- Carry de mercado en calendario civil: un missing no avanza el contexto ni reinicia staleness; nunca se inventa un retorno de fin de semana/festivo — verificado en `civil_materialization.py` y `materialization.py`.
- Fit de transformaciones/scalers estrictamente train-only en las 4 rutas (macro, fundamentales por ticker, mercado, benchmark) — verificado empíricamente contra los conteos reales persistidos (p. ej. `train_observations=2183` para CTRA/OCF, coincide exactamente con lo documentado).
- Downstream: guard central de test sellado con doble/triple capa (petición, materialización, escritura), verificado en código real, no solo en ADR.

**No se encontró ningún caso de leakage temporal, contaminación sectorial, ni acceso indebido a `test` en ningún punto del pipeline auditado.**

---

## 6. Auditoría de datos y lineage

Ver tabla maestra completa en el Manual de Equipo (`TEAM_MANUAL_v0.1.0.md`, sección "Datasets"). Resumen de capas:

1. **Fuente**: interfaz SEC certificada externa (read-only, fuera del repo) — única fuente no derivada.
2. **Nativos** (Fases 3–5): macro global/Energy/Utilities, fundamentales Energy/Utilities, precios EOD, calendario, targets — en frecuencia original, sin fusionar.
3. **Derivados/model-ready** (Fases 6–7): panel original wide (48.468×395), panel transformado (48.468×145), índices de ventanas (generativo civil 2.040, downstream 45.144, legado XNYS 1.968), benchmark enmascarado.
4. **Certificación/metadata** (Fases 8–11): constraints (25/25), contrato generativo, calibración baseline, schema downstream (156 canales), selección de modelos downstream (54 filas).

Todos los datasets nativos/derivados/de certificación son locales, ignorados por Git (`data/processed/**`), verificados contra hashes SHA-256 registrados en `docs/DATASET_REGISTRY.md`. Solo configuración, código, tests, documentación, hashes y `data/sample/*.csv` (3 archivos pequeños) están versionados. No se encontraron datos productivos, secretos ni rutas personales en archivos trackeados por Git (verificado con `git log --all --diff-filter=A` sobre patrones de nombre de secreto/credencial en los 70+ commits del historial).

Deuda documental (no bloqueante, §3 ítem 5-6): las condiciones de licencia/uso de FRED/EIA/SEC no están centralmente registradas (marcadas `not centrally recorded` en `DATASET_REGISTRY.md`); Tiingo sí tiene condición explícita verificada (no redistribución de históricos completos, ADR 0004).

---

## 7. Auditoría de reproducibilidad

- Seed común `20260731`, derivación SHA-256 estable (`sha256_uint64_big_endian_v1`), valor de referencia congelado y verificado por test (`derive_sample_seed(...) == 11606664252919911254`). `hash()` de Python confirmado ausente en todo el código de seeding (grep exhaustivo).
- Checkpoints sin pickle arbitrario (`PayloadFile.safe_payload` rechaza `.pkl`/`.pickle` y rutas absolutas/traversal), con manifest JSON portable y verificación de hash/tamaño de cada payload contra disco en `load_manifest`.
- Manifests registran config hash, hashes de schema/transform/constraints, splits, seeds, modo, calendario y, en algunos artefactos, fingerprint de código — con el matiz señalado en §3 (dos JSON locales de Fase 10 no regenerados bajo 2.0.1).
- CI Ubuntu + Windows en matriz para ambos jobs (`common-base`, `downstream-extra`); no se ejecutó CI real durante esta auditoría (solo Windows disponible localmente), por lo que la paridad exacta Linux/Windows es **NOT_VERIFIED** directamente en esta sesión — se confía en que la matriz de CI (ya versionada y activa en cada push) la cubre.
- `pip check` sin dependencias rotas; `ruff check`/`format --check` limpios; suite completa determinista (250/250, sin flakiness observada en las ejecuciones repetidas durante esta auditoría).

---

## 8. Auditoría contra el enunciado académico

Matriz completa (15 puntos del enunciado × cobertura × pendiente × responsable × evidencia esperada) incluida en el Manual de Equipo, sección "Matriz enunciado ↔ repositorio". Resumen del veredicto por bloque:

- **Definición del problema, arquitectura downstream con datos reales, baseline simple** (puntos 1, 3, 6): **resultado terminado**, congelado en la base común.
- **Tres/cuatro generadores avanzados, datasets sintéticos, mezclas reales/sintéticas, comparación, curvas de loss** (puntos 2, 4, 5, 7, 8, 9, 12): **solo infraestructura preparada**; ningún resultado final existe todavía porque Fase 12 no ha comenzado (los 4 slots son stubs vacíos, verificado).
- **GitHub reproducible, código que regenera gráficas/tablas** (puntos 10, 11): parcial — el código común (downstream, constraints, contrato) ya existe y está testeado; el código de entrenamiento por generador y el pipeline de reporting de Fase 13 no existen todavía.
- **README final, PDF, exposición de 5 minutos** (puntos 13, 14, 15): no iniciados; pertenecen a la Fase 15 (release), fuera del alcance de la base común por diseño (ADR 0010).

**Nota importante sobre el cuarto slot**: el mínimo académico verificable en el propio repositorio (ADR 0001, contexto histórico) es *tres* generadores avanzados + un baseline simple. Los cuatro slots neutrales (`generator_a`-`generator_d`) son una extensión voluntaria del equipo; no se encontró ninguna evidencia en el repositorio de que el profesor exija un cuarto generador avanzado.

---

## 9. Readiness para Fase 12

Confirmado con evidencia de código, no solo de documentación (ver también Manual de Equipo, sección "Preparación de slots"):

- Los 4 slots existen, son importables, neutrales, registrados correctamente y heredan genuinamente de `BaseSyntheticGenerator`.
- El contrato se valida offline sin datos reales, sin credenciales y sin GPU (`validate-generator-contract`, `validate-downstream-contract --fixture-safe`).
- La suite completa (250 tests) pasa sin datos locales productivos.
- Los tests contractuales genéricos (`test_model_contract.py`, `test_model_checkpoints.py`, `test_model_seeding.py`) protegen automáticamente cualquier implementación real que sustituya a un stub, sin que el integrante deba tocar la base común.
- El único requisito operativo pendiente es humano/de coordinación: la distribución del bundle privado de datos train/validation con verificación SHA-256 a los 4 integrantes (§3 ítem 5, `DOCUMENTATION_GAP`, no técnico).

**Respuesta inequívoca**: *sí*, un integrante puede empezar HOY a implementar su generador en su slot sin modificar la base común. El único bloqueo real antes de poder **entrenar con datos reales** es recibir el bundle privado — un blocker de coordinación de equipo, no de la infraestructura de código.

---

## 10. Veredicto final

### `COMMON_BASE_READY_WITH_NON_BLOCKING_WARNINGS`

La base común (`v0.1.0-common-base`, commit `065c9423c9f8a2a2c327525537883b53226e9e72`) está técnica y metodológicamente lista para que los cuatro integrantes comiencen la Fase 12. No se encontró ningún `BLOCKER_BEFORE_INDIVIDUAL_WORK`. Los siete hallazgos de §3 son warnings no bloqueantes o deuda documental/de coordinación, ya en su mayoría reconocidos explícitamente por el propio repositorio.

Warnings que el equipo debe conocer antes de operar:
1. Regenerar `baseline_manifest.json`/`baseline_quality.json` locales bajo 2.0.1 antes de usar `baseline_simple` como referencia final de comparación (no bloquea implementar los slots hoy).
2. Formalizar (aunque sea con un script simple, fuera del alcance de esta auditoría) el proceso de construcción y distribución del bundle privado de datos con `SHA256SUMS` antes de que los 4 integrantes empiecen a entrenar con datos reales.
3. Acordar explícitamente la merge policy de PR (revisores, checks) como coordinación humana, ya que no está codificada en el repositorio.

> A partir de este punto no se recomienda ampliar ni limpiar más la infraestructura común; el esfuerzo debe desplazarse a generadores, experimentos, integración, resultados y entrega.
