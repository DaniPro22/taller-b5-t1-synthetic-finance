# Mapa definitivo de fases 0–15

## Propósito

Este mapa conserva la numeración histórica del roadmap y asigna una propiedad inequívoca a cada fase. La frontera común/individual fue aceptada en [ADR 0010](DECISIONS/0010-common-base-boundary.md).

| Fase | Propósito | Estado real | Propiedad final |
|---:|---|---|---|
| 0 | Bootstrap, estructura, entorno y CI | Cerrada y fusionada | Common |
| 1 | Contratos temporales, calendarios, splits y PIT | Cerrada y fusionada | Common |
| 2 | Selección y contratos de fuentes macro | Cerrada y fusionada | Common |
| 3 | Dataset macro nativo certificado | Cerrada y fusionada | Common |
| 4 | Piloto fundamental SEC nativo | Cerrada y fusionada | Common |
| 5 | Mercado, acciones corporativas y targets a 20 sesiones | Cerrada y fusionada | Common |
| 6 | Panel original wide y joins as-of | Cerrada y fusionada | Common |
| 7 | Transformaciones, ventanas, máscaras y benchmark | Cerrada y fusionada | Common |
| 8 | Constraints económicas y contables | Cerrada y fusionada | Common |
| 9 | Contrato generativo 2.0.0 inicial y cuatro slots neutrales | Cerrada y fusionada; semántica carry reconciliada por 2.0.1 pre-release | Common |
| 10 | `baseline_simple` y materialización civil | Cerrada y fusionada | Common |
| 11 | Downstream común, controles y utility probes | Cerrada y fusionada por PR #13 | Common |
| 12 | Generación y experimentos real/sintético de cada slot | No iniciada | Individual |
| 13 | Resultados individuales y consolidación conjunta | No iniciada | Individual + Integration |
| 14 | Validación end-to-end del equipo con protocolo congelado | No iniciada | Integration |
| 15 | Freeze, release y entrega final | No iniciada | Release |

## Por qué la base común termina en la Fase 11

La Fase 11 cierra el último componente que debe ser idéntico para todos: datos, PIT, targets, transformaciones, ventanas, constraints, contrato de generación, baseline de referencia y downstream feature-dependent. A partir de ahí, generar muestras, escoger una arquitectura para cada slot y entrenarla es precisamente la contribución individual que el taller pretende comparar.

Convertir la Fase 12 en otra plataforma común duplicaría infraestructura ya certificada y podría condicionar indebidamente las arquitecturas. La comparabilidad se obtiene mediante contratos congelados, no mediante una implementación central de cada experimento.

## Lectura de las fases 12–15

### Fase 12 — Individual

Cada integrante implementa un slot neutral, entrena su modelo y genera muestras `causal_nowcast` normalizadas. Los cuatro slots comparten seeds, contrato, splits y outputs mínimos. El grid real/sintético no se redefine por slot: queda fijado en `EXPERIMENT_PROTOCOL.md`, con validation real y test sellado.

### Fase 13 — Resultados y consolidación

Cada integrante entrega sus muestras, checkpoint, curvas de loss y metadata con el schema común. El equipo construye una sola vez los mixes 100/0, 75/25, 50/50 y 25/75, entrena el mismo downstream por tarea y consolida tablas y figuras comparables sin cambiar retrospectivamente modelos, datos o criterios.

### Fase 14 — Integración end-to-end

El equipo valida ejecución reproducible, compatibilidad de outputs, constraints, causalidad y ausencia de contaminación cruzada. La autorización de evaluación final de test requiere una decisión explícita.

### Fase 15 — Release

Se congela la entrega académica final, se documentan resultados y limitaciones, y se publica la versión final acordada. Este milestone no es construcción adicional de la base común.

## Métricas, reporting y runs después de la base

El antiguo `AGENTS.md` describía un catálogo detallado de métricas, figuras y
runs como construcción común. Ese bloque no es una obligación vigente de la
base 0–11. Las métricas y outputs propios de cada generador pertenecen a las
Fases 12–13; las tablas comparables, reporting conjunto y evaluación final se
congelarán mediante un protocolo o ADR futuro antes de la integración.

Esta reasignación no autoriza test: permanece `sealed_not_evaluated` hasta la
decisión conjunta prevista para integración. El catálogo antiguo puede servir
como referencia histórica, pero no fija unilateralmente métricas, figuras o
ratios actuales.

## Cumplimiento académico vigente

La antigua matriz queda superseded únicamente en su reparto de propiedad. Los
requisitos aplicables se verifican ahora así:

| Requirement | Common-base component | Evidence | Future owner |
|---|---|---|---|
| Problema financiero | Targets y downstream comunes | ADR 0004 y ADR 0009 | Common, congelado |
| Datos comunes | Macro, fundamentales, mercado y panel PIT | `DATASET_REGISTRY.md` | Common, congelado |
| Método simple | `baseline_simple` | ADR 0008 y [MODELING_PIPELINE](MODELING_PIPELINE.md#common-simple-baseline) | Common, congelado |
| Arquitectura financiera real-only | Downstream y utility probes | ADR 0009 y [MODELING_PIPELINE](MODELING_PIPELINE.md#common-downstream) | Common, congelado |
| Cuatro generadores | Cuatro slots neutrales | Contrato vigente 2.0.1 | Individual |
| Curvas de loss | `TrainingResult` y outputs del slot | Contrato vigente 2.0.1 | Individual |
| Datos sintéticos | `RawGeneratedBatch`/`GeneratedBatch` | Contrato vigente 2.0.1 | Individual |
| Mezclas real/sintético | Grid común `EXPERIMENT_PROTOCOL.md` | Fases 12–13 | Integration |
| Misma arquitectura financiera | Utility probe fijado por tarea | ADR 0009 | Individual consume; equipo consolida |
| Versiones por dataset | Manifests, hashes y lineage | Contratos comunes | Individual + Integration |
| Comparación | Resultados compatibles por slot | PHASE_MAP Fase 13 | Integration |
| GitHub reproducible | Ramas, PR, CI y manifests | `AGENTS.md` y CI | Todos |
| Tablas y gráficas | Reporting individual y consolidado | Protocolo futuro de Fase 13 | Individual + Integration |
| README final | Documentación de release | PHASE_MAP Fase 15 | Release |
| PDF | Entrega académica final | PHASE_MAP Fase 15 | Release |

## Estado de freeze

La base técnica 0–11 está completa; las PR #15 y #16 aprobaron su gobierno y reconciliaron el contrato 2.0.1. El tag `v0.1.0-common-base` congela el último commit común verificado y es el único punto de partida autorizado para ramas individuales.
