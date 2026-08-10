# Arquitectura de la base común

La descripción detallada del recorrido se divide entre [DATA_PIPELINE](DATA_PIPELINE.md), desde fuentes hasta el panel model-ready, y [MODELING_PIPELINE](MODELING_PIPELINE.md), desde transforms y ventanas hasta generación y downstream. Este documento conserva la vista estructural.

## Estado y frontera

Las Fases 0–11 están fusionadas en `develop` y forman la base común técnica. Las Fases 12–15 son trabajo individual, integración y release según [ADR 0010](DECISIONS/0010-common-base-boundary.md); no son construcción común pendiente.

```text
FRED/EIA ──> macro nativo 5/5/5 ──────────────┐
SEC read-only ──> fundamentales nativos 6/6×10├─> panel PIT wide 48.468×395
Tiingo EOD ──> mercado + targets ─────────────┘          │
                                                        ├─> transforms train-only 48.468×145
                                                        ├─> ventanas XNYS 252/20 y 60/1
                                                        ├─> ventanas civiles 365/28
                                                        └─> benchmark diario enmascarado

transforms + ventanas + constraints
        └─> WindowBatch [B,T,28]
                 ├─> baseline_simple
                 └─> generator_a … generator_d (slots neutrales)
                           │
                           └─> RawGeneratedBatch [S,B,T,25]
                                      │
                         inversa + constraints comunes
                                      │
                              GeneratedBatch [S,B,T,25]
                                      │
                          downstream [B,60,156]
```

## Capas

### Fuentes y normalización

- Macro usa FRED/ALFRED y EIA v2 según el registry congelado.
- SEC se consume mediante la interfaz certificada y estrictamente read-only.
- Mercado y targets proceden de Tiingo EOD y calendario estadounidense certificado.
- Los builds verifican schemas, hashes, cutoff, unidades y lineage.

Los datos completos quedan locales e ignorados. Ninguna capa downstream vuelve a descargar o modifica las fuentes.

### Panel point-in-time

El panel original une macro por ámbito, fundamentales por ticker/CIK/feature y mercado por decisión. Cada valor debe cumplir `available_at_ts <= decision_timestamp`. Restatements y amendments son efectivos únicamente desde su disponibilidad.

`applicable_mask` distingue variables sectoriales; `observed_mask` distingue valores conocidos. Event flags se activan solo en la primera sesión posterior a una publicación y staleness usa días civiles.

### Transformación model-ready

`configs/data/panel_transforms.yaml` es la autoridad ejecutable. El diccionario de columnas autoriza roles y el transform state persiste parámetros e inversa.

- macro/mercado: scaler por feature;
- fundamentales: scaler por ticker × feature;
- fit exclusivamente train;
- missing neutral con máscara explícita;
- labels y niveles de precios excluidos del input.

Las declaraciones de transform en registries nativos describen procedencia y semántica; ante diferencias, no reemplazan el contrato model-ready.

### Ventanas y calendarios

- Generativas XNYS: 252 sesiones, stride 20, conservadas como artefacto histórico común.
- Generativas civiles: 365 días, stride 28, para macro/fundamentales.
- Downstream: 60 sesiones XNYS, stride uno, endpoint con target válido.

No hay padding ni cruces de split; el embargo es de 20 sesiones. Las covariables de mercado XNYS se alinean as-of hacia atrás en el calendario civil desde la última observación válida de cada feature. Contexto conocido y observación nueva tienen señales separadas; un missing no avanza el carry ni crea retornos.

### Constraints

El registry cubre 15 macro y diez fundamentales. La capa común invierte transforms, proyecta en unidades originales y `float64`, y conserva raw/projected, residual, coste, tolerancia y lineage.

`causal_nowcast` prohíbe anchors futuros y es el único modo downstream. `bridge_reconstruction` es retrospectivo. No existe hard constraint tautológico de liabilities.

### Interfaz generativa

El contrato 2.0.1 es agnóstico al framework. `WindowBatch` contiene 28 valores: 25 generables y tres retornos de contexto. Los outputs contienen exactamente las 25 variables macro/fundamentales.

Registry, seeds, materialización y checkpoints son comunes. Los cuatro slots continúan neutrales y las arquitecturas se deciden individualmente. `baseline_simple` está en un registry separado.

### Downstream

El schema congelado usa 156 canales: 28 valores, 103 canales de máscaras/contexto y 25 `generated_mask`. Un guard central impide test en materialización, fit, selección, evaluación y escritura.

Roles de evaluación:

- `train_mean`: control incondicional de ambas tareas;
- `volatility_persistence`: control económico de volatilidad;
- TCN c16/lr 0.001: utility probe de volatilidad;
- TCN c32/lr 0.0003: utility probe de retorno.

Los feature sets son market-only, macro/fundamentales originales y macro/fundamentales sintéticos. Validation permanece real y test `sealed_not_evaluated`.

## Versiones

- Proyecto/config común: `configs/project.yaml`.
- Paquete Python: `pyproject.toml`.
- Contrato generativo: `configs/models/common_contract.yaml`, versión 2.0.1.
- Contrato downstream: `configs/downstream/common.yaml`, versión 1.0.0.

Cambiar una versión no implica cambiar automáticamente las demás.

## Propiedad posterior al handoff

La base común finaliza aquí. Cada integrante implementa exclusivamente su slot y entrega outputs compatibles. La consolidación usa contracts, hashes y manifests; no exige frameworks o arquitecturas iguales. Los cambios comunes futuros requieren issue, ADR si procede y PR separada.
