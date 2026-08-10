# Archivo histórico

Este directorio conserva la historia de investigación y validación que explica
cómo se alcanzó la base común. No es una fuente normativa ni sustituye ADR,
configuraciones, schemas, contratos o documentación activa.

Fuentes de verdad actuales:

1. `AGENTS.md` para operación y seguridad;
2. ADR Accepted para decisiones;
3. `configs/`, schemas y contratos para valores ejecutables;
4. `COMMON_PHASE_STATUS.md` y `NEXT_ACTION.md` para estado;
5. documentación activa para explicación.

Los documentos originales consolidados siguen recuperables mediante `git log`
y `git show`. El archivo elimina prompts, instrucciones ya ejecutadas y estado
temporal, pero conserva alternativas, evidencia cuantitativa, limitaciones,
warnings y trazabilidad.

## Inventario previo a la consolidación

Inventario realizado sobre `develop@ee2183cbf3e00c175bb1645c29d9d23381eee286`:
48 documentos Markdown/RST y 4.713 líneas.

| Archivo | Categoría y propósito | Estado / normativa | Información única | Referencias | Acción |
|---|---|---|---|---|---|
| `.github/ISSUE_TEMPLATE/phase-task.md` | plantilla de issue | activa, operativa | estructura de coordinación | GitHub | KEEP |
| `.github/pull_request_template.md` | plantilla de PR | activa, operativa | checklist de revisión | GitHub | KEEP |
| `AGENTS.md` | normas operativas | activa, normativa | permisos y seguridad | documentación activa | UPDATE |
| `README.md` | entrada al proyecto | activa, explicativa | resumen y arranque | repositorio | UPDATE |
| `data/README.md` | política del árbol de datos | activa, operativa | versionado de datos | README | KEEP |
| `docs/ARCHITECTURE.md` | arquitectura | activa, referencia | límites de capas | START_HERE | UPDATE |
| `docs/BENCHMARK_MASKED_DAILY.md` | benchmark Fase 7 | activa fragmentada | conteos y manifest | START_HERE/registry | CONSOLIDATE |
| `docs/CODEX_SEC_DATA_HANDOFF.md` | instrucción SEC inicial | histórica | rutas y artefactos esperados | discovery | DELETE_AFTER_CONSOLIDATION |
| `docs/COMMON_PHASE_STATUS.md` | estado | activa, autoridad de estado | heads y milestones | AGENTS/START_HERE | UPDATE |
| `docs/CONSTRAINTS.md` | motor de constraints | activa fragmentada | secuencia de proyección | handoff/registry | CONSOLIDATE |
| `docs/CONSTRAINT_AUDIT.md` | auditoría Fase 8 | histórica | mapping y tolerancias | sin inbound | DELETE_AFTER_CONSOLIDATION |
| `docs/CONTRIBUTING.md` | contribución | activa, operativa | flujo de cambios | START_HERE | KEEP |
| `docs/DATASET_REGISTRY.md` | registro de artefactos | activa, autoridad documental | shapes/hashes/estado | navegación | UPDATE |
| `docs/DATA_CONTRACTS.md` | contratos de datos | activa, referencia | schemas y claves | START_HERE | KEEP |
| `docs/DECISIONS/0001-project-scope.md` | ADR de alcance | histórica/normativa Accepted | decisión de alcance | índice ADR | HISTORICAL_ADR_KEEP |
| `docs/DECISIONS/0002-macro-mvp-blocked-series.md` | ADR macro inicial | histórica Proposed | bloqueos iniciales | índice ADR | HISTORICAL_ADR_KEEP |
| `docs/DECISIONS/0003-macro-scope-realignment.md` | ADR macro final | normativa Accepted | selección 15 series | índice ADR | HISTORICAL_ADR_KEEP |
| `docs/DECISIONS/0004-market-source-and-targets.md` | ADR mercado | normativa Accepted | proveedor y targets | índice ADR | HISTORICAL_ADR_KEEP |
| `docs/DECISIONS/0005-phase7-model-ready-contract.md` | ADR model-ready | normativa Accepted | transforms/ventanas | índice ADR | HISTORICAL_ADR_KEEP |
| `docs/DECISIONS/0006-constraint-policy.md` | ADR constraints | normativa Accepted | proyección causal/bridge | índice ADR | HISTORICAL_ADR_KEEP |
| `docs/DECISIONS/0007-generator-interface.md` | ADR interfaz | normativa Accepted | contrato generativo | índice ADR | HISTORICAL_ADR_KEEP |
| `docs/DECISIONS/0008-simple-generator.md` | ADR baseline | normativa Accepted | baseline/rejilla civil | índice ADR | HISTORICAL_ADR_KEEP |
| `docs/DECISIONS/0009-common-downstream.md` | ADR downstream | normativa Accepted | tareas/controles/probes | índice ADR | HISTORICAL_ADR_KEEP |
| `docs/DECISIONS/0010-common-base-boundary.md` | ADR de frontera | normativa Accepted | common/individual | índice ADR | HISTORICAL_ADR_KEEP |
| `docs/DECISIONS/README.md` | índice ADR | activa, normativa por enlace | estado/supersesiones | navegación | KEEP |
| `docs/DISCOVERY_INVENTORY.md` | inventario Fase 0 | histórica | evidencia SEC completa | handoff SEC | DELETE_AFTER_CONSOLIDATION |
| `docs/DOWNSTREAM_COMMON.md` | downstream Fase 11 | activa fragmentada | schema, roles y límites | metodología/handoff | CONSOLIDATE |
| `docs/DOWNSTREAM_PRE_PR_AUDIT.md` | auditoría pre-PR | histórica | diagnósticos de modelos/gates | sin inbound | DELETE_AFTER_CONSOLIDATION |
| `docs/FUNDAMENTALS_AUDIT.md` | auditoría SEC | histórica | ranking/cobertura/restatements | sin inbound | DELETE_AFTER_CONSOLIDATION |
| `docs/FUNDAMENTALS_PILOT.md` | producto fundamental | activa fragmentada | outputs y cobertura | registry | CONSOLIDATE |
| `docs/FUNDAMENTALS_SELECTION_PROPOSAL.md` | selección fundamental | histórica | universo final y exclusiones | sin inbound | DELETE_AFTER_CONSOLIDATION |
| `docs/GENERATOR_INTERFACE.md` | interfaz generativa | activa, contrato explicativo | shapes/seeds/checkpoints | navegación | KEEP |
| `docs/MACRO_MVP.md` | producto macro | activa fragmentada | ingesta/disponibilidad | metodología/registry | CONSOLIDATE |
| `docs/MACRO_SELECTION_PROPOSAL.md` | selección macro | histórica | endpoints y decisión 5/5/5 | sin inbound | DELETE_AFTER_CONSOLIDATION |
| `docs/MACRO_VARIABLE_CANDIDATES.md` | candidatos macro | histórica | alternativas/rechazos | sin inbound | DELETE_AFTER_CONSOLIDATION |
| `docs/MARKET_AND_TARGETS.md` | producto de mercado | activa fragmentada | calendario/targets/quality | START_HERE/registry | CONSOLIDATE |
| `docs/MARKET_AND_TARGETS_PROPOSAL.md` | propuesta de mercado | histórica | fórmulas/gates/aliases | sin inbound | DELETE_AFTER_CONSOLIDATION |
| `docs/MARKET_SOURCE_AUDIT.md` | auditoría Tiingo | histórica | cobertura/licencia/identidad | sin inbound | DELETE_AFTER_CONSOLIDATION |
| `docs/METHODOLOGY.md` | metodología común | activa, referencia científica | pregunta/limitaciones | navegación | UPDATE |
| `docs/NEXT_ACTION.md` | próxima acción | activa, autoridad de estado | secuencia pre-release | AGENTS/START_HERE | UPDATE |
| `docs/PANEL_ORIGINAL.md` | panel Fase 6 | activa fragmentada | join as-of/roles/quality | START_HERE/registry | CONSOLIDATE |
| `docs/PHASE7_CORRECTIVE_AUDIT.md` | auditoría correctiva | histórica | bug scaler/round-trip | sin inbound | DELETE_AFTER_CONSOLIDATION |
| `docs/PHASE7_TRANSFORMS_WINDOWS.md` | model-ready Fase 7 | activa fragmentada | transforms/ventanas | START_HERE/registry | CONSOLIDATE |
| `docs/PHASE_MAP.md` | roadmap | activa, autoridad de propiedad | fases 0–15 | navegación | UPDATE |
| `docs/PIT_AND_LEAKAGE.md` | controles PIT | activa, normativa explicativa | invariantes anti-leakage | handoff | KEEP |
| `docs/SIMPLE_BASELINE.md` | baseline Fase 10 | activa fragmentada | calibración/índice civil | START_HERE/registry | CONSOLIDATE |
| `docs/START_HERE.md` | router documental | activa, navegación | rutas de lectura | README/AGENTS | UPDATE |
| `docs/TEAM_HANDOFF.md` | handoff | activa, operativa | contrato de trabajo individual | navegación | UPDATE |

Ningún documento quedó clasificado `UNCERTAIN_DO_NOT_TOUCH`. Los 20 candidatos
a retirada se eliminaron únicamente después de crear y revisar sus destinos.

## Matriz de cobertura de originales retirados

| Original | Sección o tema único | Destino | Sección de destino | Fuente normativa | Preservado | Safe to delete |
|---|---|---|---|---|---|---|
| `CODEX_SEC_DATA_HANDOFF.md` | seis artefactos SEC, DuckDB opcional, legado 3.181×24 | `DATA_DISCOVERY_HISTORY.md` | Corrección SEC | config SEC / ADR 0001 | Sí | YES |
| `DISCOVERY_INVENTORY.md` | 3.533×137, 95 features, universos, hashes y exclusión legado | `DATA_DISCOVERY_HISTORY.md` | Evidencia SEC | config SEC / registry | Sí | YES |
| `MACRO_SELECTION_PROPOSAL.md` | endpoints EIA, muestra live, selección 5/5/5 y riesgos | `DATA_DISCOVERY_HISTORY.md` | Selección macro | ADR 0003 / macro YAML | Sí | YES |
| `MACRO_VARIABLE_CANDIDATES.md` | 31 candidatos, suplentes y códigos FRED rechazados | `DATA_DISCOVERY_HISTORY.md` | Alternativas macro | ADR 0003 | Sí | YES |
| `FUNDAMENTALS_AUDIT.md` | ranking train-only, cobertura, restatements y warnings | `DATA_DISCOVERY_HISTORY.md` | Selección fundamental | fundamentals YAML | Sí | YES |
| `FUNDAMENTALS_SELECTION_PROPOSAL.md` | 12 empresas, diez magnitudes, gate de viabilidad | `DATA_DISCOVERY_HISTORY.md` | Decisión fundamental | fundamentals YAML | Sí | YES |
| `MARKET_SOURCE_AUDIT.md` | Tiingo, cobertura, términos, CTRA/COG y rate limit | `DATA_DISCOVERY_HISTORY.md` | Selección de mercado | ADR 0004 / market YAML | Sí | YES |
| `MARKET_AND_TARGETS_PROPOSAL.md` | fórmula RV20/return20, calendario y gates | `DATA_DISCOVERY_HISTORY.md` | Decisión de mercado | ADR 0004 | Sí | YES |
| `CONSTRAINT_AUDIT.md` | mapping 25/25, tolerancias, liabilities diagnóstica | `PIPELINE_VALIDATION_HISTORY.md` | Auditoría de constraints | ADR 0006 / configs constraints | Sí | YES |
| `PHASE7_CORRECTIVE_AUDIT.md` | CTRA–OCF, 59.985 benchmark y round-trip float32 | `PIPELINE_VALIDATION_HISTORY.md` | Correcciones Fase 7 | ADR 0005 | Sí | YES |
| `DOWNSTREAM_PRE_PR_AUDIT.md` | schema 156, Ridge/TCN, test sellado, capex y gates | `PIPELINE_VALIDATION_HISTORY.md` | Auditoría downstream | ADR 0009 | Sí | YES |
| `MACRO_MVP.md` | ingesta, lag y latest-vintage | `DATA_PIPELINE.md` | Macro | macro YAML / ADR 0003 | Sí | YES |
| `FUNDAMENTALS_PILOT.md` | outputs, cobertura y quality | `DATA_PIPELINE.md` | Fundamentales | fundamentals YAML | Sí | YES |
| `MARKET_AND_TARGETS.md` | outputs, 4.039 sesiones, targets y acciones corporativas | `DATA_PIPELINE.md` | Mercado y targets | market YAML / ADR 0004 | Sí | YES |
| `PANEL_ORIGINAL.md` | panel 48.468×395, joins, roles y targets inválidos | `DATA_PIPELINE.md` | Panel PIT | panel config / contracts | Sí | YES |
| `PHASE7_TRANSFORMS_WINDOWS.md` | transforms, scaler, ventanas y outputs | `MODELING_PIPELINE.md` | Model-ready y ventanas | panel transforms / ADR 0005 | Sí | YES |
| `CONSTRAINTS.md` | orden de proyección y modos | `MODELING_PIPELINE.md` | Constraints | ADR 0006 / configs constraints | Sí | YES |
| `BENCHMARK_MASKED_DAILY.md` | máscaras, conteos y manifest test | `MODELING_PIPELINE.md` y `PIPELINE_VALIDATION_HISTORY.md` | Benchmark | benchmark YAML / ADR 0005 | Sí | YES |
| `SIMPLE_BASELINE.md` | baseline, NLL y reproducibilidad civil | `MODELING_PIPELINE.md` y `PIPELINE_VALIDATION_HISTORY.md` | Baseline | baseline YAML / ADR 0008 | Sí | YES |
| `DOWNSTREAM_COMMON.md` | dataset, controles, probes, adapter y limitaciones | `MODELING_PIPELINE.md` y `PIPELINE_VALIDATION_HISTORY.md` | Downstream | downstream configs / ADR 0009 | Sí | YES |

## Documentos de historia

- [Historia de descubrimiento y selección de datos](DATA_DISCOVERY_HISTORY.md)
- [Historia de validación del pipeline](PIPELINE_VALIDATION_HISTORY.md)

