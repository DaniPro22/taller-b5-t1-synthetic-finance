# AGENTS.md — Normas operativas del repositorio

## 1. Misión y alcance

Este repositorio contiene la base común del Taller B5-T1 de finanzas sintéticas. Las Fases 0–11 constituyen esa base común y están técnicamente completadas en `develop`. La frontera de alcance está aprobada en [ADR 0010](docs/DECISIONS/0010-common-base-boundary.md).

El trabajo posterior se reparte así:

- Fase 12: experimentación individual real/sintética de cada generador.
- Fase 13: resultados individuales y consolidación conjunta.
- Fase 14: validación end-to-end del equipo.
- Fase 15: release final.

La base común no se amplía por conveniencia de una implementación individual. Cualquier cambio común exige discusión, ADR cuando corresponda, PR independiente y revisión del equipo.

## 2. Lectura obligatoria

Antes de trabajar, leer en este orden:

1. [START_HERE](docs/START_HERE.md).
2. [PHASE_MAP](docs/PHASE_MAP.md).
3. [METHODOLOGY](docs/METHODOLOGY.md).
4. [TEAM_HANDOFF](docs/TEAM_HANDOFF.md).
5. [COMMON_PHASE_STATUS](docs/COMMON_PHASE_STATUS.md) y [NEXT_ACTION](docs/NEXT_ACTION.md).
6. Las ADR vigentes indexadas en [docs/DECISIONS/README.md](docs/DECISIONS/README.md).

## 3. Fuentes de verdad

Aplicar esta precedencia:

1. Estas normas operativas para permisos, seguridad y proceso.
2. ADR Accepted para decisiones arquitectónicas y metodológicas.
3. Configuración y contratos versionados para valores ejecutables.
4. Schemas/manifests certificados para forma, hashes y lineage de artefactos.
5. Documentos especializados para explicación y uso.
6. `COMMON_PHASE_STATUS.md` para estado; `NEXT_ACTION.md` para la única acción autorizada.

Reglas específicas:

- `configs/data/panel_transforms.yaml` es la autoridad ejecutable de las transformaciones model-ready.
- `configs/models/common_contract.yaml` congela el contrato generativo 2.0.1.
- `configs/splits/default.yaml` congela splits y embargo.
- Las rutas y secretos se resuelven mediante entorno; nunca se imprimen ni versionan.
- La semántica feature-specific del carry XNYS→`civil_daily` está reconciliada en el contrato 2.0.1 y no puede reinterpretarse desde un slot individual. El tag común sigue bloqueado hasta completar las PR 3–6 y la auditoría final pre-release.

Si dos fuentes normativas se contradicen, detenerse y documentar el conflicto. No elegir silenciosamente.

## 4. Contratos comunes congelados

- Universo: 12 empresas, seis Energy y seis Utilities; XLE, XLU y SPY son contexto de mercado.
- Datos generativos: 15 variables macro y 10 fundamentales.
- Entrada generativa: 28 canales de valores, con 25 macro/fundamentales y tres retornos de mercado causales.
- Salida generativa: exclusivamente las 25 variables macro/fundamentales.
- Slots neutrales: `generator_a`, `generator_b`, `generator_c`, `generator_d`.
- Cada integrante decide la arquitectura de su slot; los nombres neutrales no se reinterpretan en la base.
- Los cinco ratios históricos no son un default congelado. Cada experimento individual debe declarar y justificar sus ratios sin cambiar el protocolo común.
- `baseline_simple` es el método de referencia compartido y no sustituye a los cuatro slots.
- Los targets son labels externos, nunca features.
- Los niveles raw/adjusted de precios son trazabilidad, no inputs entrenables.

No cambiar estos contratos desde una rama individual.

## 5. Reglas temporales y point-in-time

- Toda unión debe cumplir `source_available_at_ts <= decision_timestamp`.
- No usar `period_end` ni `reference_date` como disponibilidad.
- `causal_nowcast` es el único modo permitido para downstream.
- `bridge_reconstruction` es retrospectivo y queda prohibido para downstream.
- Macro y fundamentales latentes usan calendario `civil_daily`.
- Mercado, decisiones y targets usan calendario `XNYS`.
- La alineación civil/XNYS debe ser as-of hacia atrás y auditable.
- Splits y embargo se consumen de la configuración congelada.
- Fit, scalers, transforms y estadísticas estructurales usan train exclusivamente, salvo selección explícita con validation ya autorizada.
- Test permanece `sealed_not_evaluated`: no se materializan valores ni labels, no se predice, no se evalúa y no influye en decisiones.

## 6. Datos, máscaras y restricciones

- No imputar, interpolar, winsorizar ni hacer forward-fill salvo decisión común explícita.
- Distinguir `observed_mask`, `applicable_mask`, `conditioning_observed_mask`, `anchor_mask`, `generation_mask` y flags de evento según su contrato.
- Una variable no aplicable no es missing imputable.
- Restatements y amendments solo son efectivos desde `available_at_ts`.
- La clave fundamental mínima es:
  `(ticker, cik, feature_id, period_end, available_at_ts, accession_number)`.
- Las restricciones se aplican en unidades originales, en `float64`, y conservan raw/projected.
- No aplicar constraints macro/fundamentales a los tres retornos de mercado.
- No añadir liabilities ni nuevas features a los registries congelados desde trabajo individual.

## 7. Trabajo individual permitido

Cada integrante puede modificar, en su propia rama:

- el directorio de su slot `src/synthfinance/models/generator_*`;
- tests específicos de su implementación;
- configuración específica nueva de su modelo;
- documentación y manifests de su experimento;
- outputs locales ignorados por Git dentro de su run directory.

No puede modificar unilateralmente:

- otros slots;
- contratos comunes, orden de features o versiones;
- datasets, splits, transforms, masks, constraints, targets o downstream congelado;
- seeds y protocolo comparativo comunes;
- código de ingesta o datos fuente;
- `develop` directamente.

Si una implementación necesita cambiar la base, abrir primero un issue con evidencia y proponer una PR común separada. No incluir el cambio de infraestructura dentro de la PR del modelo.

## 8. Interfaz de generadores

Todo slot implementa `BaseSyntheticGenerator` con:

- `fit(train_batch, validation_batch, context)`;
- `sample_raw(conditioning_batch, num_samples, context)`;
- `save(checkpoint_dir)`;
- `load(checkpoint_dir)`;
- capabilities y versión contractual.

El generador produce `RawGeneratedBatch`; la inversión de transforms y la proyección de constraints pertenecen a la capa común. Debe preservar feature order, schemas, seeds, sample IDs, calendarios, modos, hashes y lineage.

Un módulo individual no puede descargar datos, redefinir splits, recalcular máscaras, acceder a test, implementar constraints propios ni escribir fuera de su run directory.

## 9. Reproducibilidad y almacenamiento

- Seed base común: `20260731`.
- Derivación: SHA-256 estable; nunca `hash()` de Python.
- NumPy: PCG64 cuando aplique.
- Checkpoints: manifest común y payload seguro; no pickle como contrato.
- Rutas almacenadas: relativas y portables.
- No versionar datos completos, respuestas raw, caché SEC, `.env`, secretos, checkpoints pesados, runs ni outputs procesados.
- Se pueden versionar configs, schemas, hashes, manifests contractuales y muestras pequeñas permitidas.
- Nunca mostrar ni registrar claves API.

## 10. Flujo Git y revisión

- Partir de `develop` actualizado y limpio.
- Usar una rama dedicada; nunca modificar `develop` directamente.
- Mantener commits lógicos y acotados.
- No reescribir historia publicada sin autorización.
- No mezclar cambios comunes e individuales en una PR.
- No hacer merge sin revisión y CI verde.
- Las ramas individuales deben partir del tag común cuando exista; mientras el tag esté pendiente, esperar autorización explícita.

## 11. Validación mínima

Ejecutar en proporción al cambio y según CI:

```bash
python -m pytest
ruff check .
ruff format --check .
pre-commit run --all-files
git diff --check
```

Para documentación, verificar además enlaces, referencias obsoletas, rutas personales y secretos. Para cambios de contrato o implementación, ejecutar también los validadores CLI aplicables.

No ejecutar pipelines productivos ni entrenamientos si la tarea no los autoriza.

## 12. Condiciones de parada

Detenerse si aparece:

- leakage o acceso no autorizado a test;
- contradicción entre ADR, config y contrato;
- modificación accidental de datos fuente;
- secreto o ruta personal en el diff;
- necesidad de cambiar la base desde un trabajo individual;
- resultado no reproducible o hash incompatible.

La base técnica está completada, pero su freeze/release `v0.1.0-common-base` permanece pendiente del programa pre-release. No iniciar trabajo individual hasta que el punto de partida se etiquete o el equipo autorice expresamente otro commit.
