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
| 9 | Contrato generativo 2.0.0 y cuatro slots neutrales | Cerrada y fusionada | Common |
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

Cada integrante implementa un slot neutral y ejecuta su protocolo real/sintético. No existe una lista común obligatoria de cinco ratios. Cada experimento declara sus ratios, seeds, muestras y costes, manteniendo validation real y test sellado.

### Fase 13 — Resultados y consolidación

Cada integrante entrega resultados con el schema común. El equipo consolida tablas comparables sin cambiar retrospectivamente modelos, datos o criterios.

### Fase 14 — Integración end-to-end

El equipo valida ejecución reproducible, compatibilidad de outputs, constraints, causalidad y ausencia de contaminación cruzada. La autorización de evaluación final de test requiere una decisión explícita.

### Fase 15 — Release

Se congela la entrega académica final, se documentan resultados y limitaciones, y se publica la versión final acordada. Este milestone no es construcción adicional de la base común.

## Estado de freeze

La base técnica 0–11 está completa. El tag `v0.1.0-common-base` queda pendiente de aprobar esta documentación de gobierno y señalar el commit definitivo de handoff.
