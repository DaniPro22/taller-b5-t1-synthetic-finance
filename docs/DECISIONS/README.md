# Índice de decisiones arquitectónicas

Las ADR registran decisiones duraderas. Una ADR Accepted es normativa dentro de su ámbito; una ADR Proposed no debe tratarse como decisión vigente. Cuando una ADR posterior aclara o reemplaza parte de otra, se indica en la última columna.

| ADR | Título | Estado | Decisión principal | Vigencia |
|---|---|---|---|---|
| [0001](0001-project-scope.md) | Alcance del proyecto | Accepted | Define problema financiero y base reproducible | Vigente; frontera de fases posteriores aclarada por ADR 0010 |
| [0002](0002-macro-mvp-blocked-series.md) | Series macro bloqueadas | Proposed | Registra bloqueos y alternativas iniciales | Histórica; selección reemplazada por ADR 0003 |
| [0003](0003-macro-scope-realignment.md) | Realineación del alcance macro | Accepted | Congela 15 variables macro con reparto 5/5/5 | Vigente |
| [0004](0004-market-source-and-targets.md) | Fuente de mercado y targets | Accepted | Tiingo EOD, calendario y targets a 20 sesiones | Vigente |
| [0005](0005-phase7-model-ready-contract.md) | Contrato model-ready de Fase 7 | Accepted | Transforms, máscaras, ventanas y benchmark | Vigente; transforms ejecutables en `panel_transforms.yaml` |
| [0006](0006-constraint-policy.md) | Política de constraints | Accepted | Constraints originales, causal/bridge y proyección auditable | Vigente |
| [0007](0007-generator-interface.md) | Interfaz generativa | Accepted | Contrato agnóstico, shapes y cuatro slots neutrales | Vigente; semántica carry 2.0.0 supersedida de forma limitada por 2.0.1 |
| [0008](0008-simple-generator.md) | Generador simple | Accepted | Baseline común y rejilla civil de 365 días | Vigente; baseline actualizado a contrato 2.0.1 |
| [0009](0009-common-downstream.md) | Downstream común | Accepted | Dataset 60 sesiones, controles y utility probes | Vigente; trabajo real/sintético posterior aclarado por ADR 0010 |
| [0010](0010-common-base-boundary.md) | Frontera común/individual | Accepted | Fases 0–11 comunes; 12 individual; 13–15 integración/release | Vigente; registra cierre pre-release del carry en 2.0.1 |

## Proceso

1. Crear una ADR Proposed cuando una decisión modifique comportamiento, contratos o alcance compartido.
2. Enumerar alternativas, consecuencias y compatibilidad.
3. Obtener aprobación humana antes de marcarla Accepted.
4. No reescribir decisiones históricas: añadir una ADR que las aclare o superseda.
5. Actualizar este índice en la misma PR.
