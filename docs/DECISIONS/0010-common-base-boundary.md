# ADR 0010 — Frontera entre base común, trabajo individual e integración

- Estado: **Accepted**
- Fecha: 2026-08-09
- Ámbito: gobierno del roadmap y handoff

## Contexto

El roadmap original llegaba hasta la Fase 15 porque describía el ciclo completo del taller: construcción común, implementación de generadores, experimentación, integración y release. Esa numeración se interpretó en algunos documentos como si las quince fases fueran construcción de infraestructura común.

Tras cerrar el downstream en la Fase 11, el repositorio ya ofrece contratos idénticos para datos, PIT, calendarios, transforms, masks, constraints, generación y evaluación financiera. Prolongar la base común hasta ejecutar todas las mixtures o implementar arquitecturas avanzadas invadiría el trabajo individual y añadiría una plataforma sin necesidad demostrada.

## Decisión

1. Las Fases 0–11 constituyen la base común técnica.
2. La Fase 12 pertenece a la experimentación individual real/sintética de cada generador.
3. La Fase 13 contiene resultados individuales y su consolidación conjunta.
4. La Fase 14 es validación end-to-end del equipo.
5. La Fase 15 es el release final del proyecto.
6. No se congelan cinco ratios real/sintético por defecto. Cada experimento debe declarar sus ratios y mantener el protocolo comparable.
7. `generator_a`, `generator_b`, `generator_c` y `generator_d` permanecen como slots neutrales. La arquitectura y su justificación corresponden al integrante responsable.
8. `configs/data/panel_transforms.yaml` es la autoridad ejecutable para las transformaciones model-ready.
9. El test financiero permanece `sealed_not_evaluated` hasta autorización conjunta explícita.
10. El freeze y el tag `v0.1.0-common-base` son un milestone posterior a la aprobación del handoff documental y a la resolución de la deuda contractual pre-release descrita abajo; la base técnica no se reabre por el trámite documental.

## Qué queda congelado

- universo, fuentes, fechas, splits y embargo;
- targets y reglas de validez;
- transforms, máscaras y orden de features;
- constraints, modos y calendarios;
- contrato generativo vigente 2.0.1, shapes 28→25 y seeds comunes, congelado frente a cambios individuales;
- downstream de 60 sesiones, controles y utility probes;
- reglas de test sellado, manifests, provenance y lineage.

## Qué puede modificar cada integrante

Cada integrante puede implementar su slot, sus tests y configuración específica, y producir runs ignorados por Git. Puede elegir arquitectura e hiperparámetros propios y declarar ratios experimentales, siempre que no cambie los contratos comunes ni utilice test.

## Qué no puede modificar unilateralmente

Ningún integrante puede cambiar datasets, targets, splits, transforms, constraints, contrato 2.0.1, downstream congelado, otros slots o política de test. Una necesidad común se plantea mediante issue, ADR si cambia una decisión y PR separada revisada por el equipo.

## Deuda contractual pre-release cerrada en 2.0.1

La PR #15 registró una inconsistencia en el carry XNYS→`civil_daily`:

- `configs/models/common_contract.yaml` y ADR 0007 describen el último retorno arrastrado con `observed_mask=0` en fechas no bursátiles;
- ADR 0008, `baseline_simple`, la materialización civil y sus tests posteriores tratan ese retorno, una vez existe una observación previa, como contexto conocido; un flag separado indica que no llegó una nueva observación de mercado.

La decisión humana posterior la clasificó como
`PRODUCTIVE_BEHAVIOR_CHANGE` y aprobó 2.0.1. La materialización selecciona,
feature por feature, la última fila con valor finito y `observed_mask=1`.
`conditioning_observed_mask` representa contexto válido conocido y
`market_new_observation_flag` una observación válida recibida en la fecha; un
missing no avanza el carry y el valor neutral anterior a la primera observación
no se vuelve disponible.

La deuda queda `CLOSED` en el head de la remediación cuando config, código y
tests certifican 2.0.1. Los feature schemas permanecen invariantes y los
checkpoints 2.0.0 se rechazan bajo 2.0.1. El tag `v0.1.0-common-base` no puede
crearse hasta verificar esta PR después del merge. Los integrantes no deben
reinterpretar la semántica en ramas individuales.

## Integración futura

Los outputs individuales se incorporarán mediante schemas, hashes, manifests y tablas comparables. La consolidación no presupone que los cuatro métodos compartan framework ni arquitectura. La evaluación final de test solo podrá realizarse una vez congeladas las contribuciones y autorizado el protocolo de integración.

## Consecuencias

### Positivas

- separa infraestructura compartida de contribución científica individual;
- evita duplicar una plataforma de mixtures;
- preserva neutralidad arquitectónica y comparabilidad contractual;
- permite etiquetar una base estable antes del trabajo individual.

### Costes y límites

- cada integrante debe documentar sus ratios y recursos de forma explícita;
- cualquier cambio de base requiere coordinación adicional;
- la integración necesita validar que los outputs individuales respetan exactamente los contratos.

## Relación con decisiones anteriores

Esta ADR no altera decisiones científicas o técnicas de las ADR 0003–0009. Aclara y reemplaza únicamente la frontera de fases y las responsabilidades posteriores descritas narrativamente en ADR 0001, en antiguas versiones de `AGENTS.md` y en referencias preparatorias de ADR 0009. ADR 0002 continúa como registro histórico Proposed y su selección macro fue reemplazada por ADR 0003.
