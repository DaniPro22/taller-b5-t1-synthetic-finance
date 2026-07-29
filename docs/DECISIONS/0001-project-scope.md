# ADR 0001 — Alcance, límites y secuencia de la base común

- Estado: **Propuesta**
- Fecha: 2026-07-29
- Decisores: responsable de la base común y equipo B5-T1
- Contrato de referencia: `AGENTS.md`, versión declarada `0.1.0`

## Contexto

El equipo necesita comparar tres generadores condicionales de series temporales
y un baseline simple sin construir cuatro pipelines incompatibles. La base
común debe fijar datos, disponibilidad point-in-time, máscaras, splits,
restricciones, modelo downstream, métricas y formatos antes de repartir los
modelos.

La inspección inicial encontró datos SEC aprovechables, pero no la tabla ni el
schema descritos literalmente en `AGENTS.md`. También encontró un DuckDB cuyas
vistas dependen de rutas absolutas obsoletas.

## Decisiones ya fijadas por el contrato

Estas decisiones no se reabren en esta ADR:

1. El objetivo primario es predecir `log(RV20 + epsilon)` para exposición
   Energy–Utilities.
2. Los splits son cronológicos, configurables y con embargo de 20 sesiones.
3. Todas las transformaciones se ajustan solo con train.
4. El test es siempre real y no participa en tuning.
5. Los generadores comparten `WindowBatch`, `GeneratedBatch`, máscaras,
   constraints, seeds, mixtures, downstream y métricas.
6. La base implementa únicamente el baseline; TimeGAN, TimeVAE y difusión son
   stubs hasta el freeze.
7. La base se congela en `v0.1.0-common-base`.

## Propuesta

### 1. Límite del repositorio

Crear un repositorio independiente en:

```text
Modulo_5_IA_Generativa/taller-b5-t1-synthetic-finance
```

Los materiales docentes y los datos completos permanecen fuera. El acceso a
datos se realiza por variables de entorno y adaptadores read-only.

### 2. Estrategia Git

- `main` es estable.
- `develop` integra la base.
- Cada fase usa una rama secuencial `feature/common-*` desde `develop`.
- Las ramas `model/timegan`, `model/timevae` y `model/diffusion` se crean
  exclusivamente desde `v0.1.0-common-base`.
- `analysis/final-report` se crea después de integrar los modelos.
- Feature PRs se integran en `develop`; el freeze se integra de `develop` a
  `main`.

### 3. Entorno propuesto para Fase 1

- Python 3.11 explícito, no el Python 3.14 global.
- `requirements-lock.txt` como lock legible por el equipo.
- `pip install -e .` como interfaz obligatoria.
- PyTorch, pandas, NumPy, PyArrow, DuckDB y scikit-learn.
- Typer para CLI.
- Pydantic y PyYAML para contratos/configuración.
- pytest y ruff como checks iniciales.

Esta selección implementa el stack permitido por `AGENTS.md` y prioriza un
bootstrap sencillo en Windows.

### 4. Frontera de datos SEC

La Fase 4 construirá un adaptador read-only. No reimplementará el descargador
SEC ni modificará los datos del TFM.

Fuente candidata:

```text
SEC_PROCESSED_ROOT=
C:/Users/dgall/Desktop/Master_MIAX_14/TFM/data/processed
```

El Parquet `features_fundamental_by_filing.parquet` puede servir para desarrollar
el contrato del adaptador, pero no se declara todavía fuente definitiva porque
difiere del schema esperado.

`SEC_DUCKDB_PATH` permanecerá sin configurar como fuente válida mientras sus
vistas contengan rutas antiguas. El comando `doctor` deberá detectarlo y
explicarlo sin modificar la base.

### 5. Política de datos y licencia

- No versionar datos descargables, SEC completo, DuckDB, secretos ni
  checkpoints pesados.
- Versionar configs, manifests, hashes, schemas y muestras pequeñas.
- Aplicar licencia MIT al código original del grupo.
- No redistribuir materiales docentes sin autorización expresa.

### 6. Implementación incremental

| Orden | Rama | Resultado |
|---:|---|---|
| 0 | `feature/common-discovery` | inventario, riesgos, árbol y ADR |
| 1 | `feature/common-scaffold` | package, config, CLI, logging, seeds y CI |
| 2 | `feature/common-contracts` | schemas, calendarios, PIT, splits y tests |
| 3 | `feature/common-macro-mvp` | registry y adaptadores macro |
| 4 | `feature/common-fundamentals` | adaptador SEC y selector piloto |
| 5 | `feature/common-benchmark` | transforms, ventanas y máscaras |
| 6 | `feature/common-constraints` | API y proyección |
| 7 | `feature/common-baseline` | protocolo, stubs y baseline |
| 8 | `feature/common-downstream` | target, TCN y mixtures |
| 9 | `feature/common-reporting` | métricas, figuras y run registry |
| 10 | `feature/common-handoff` | reproducción, docs y freeze |

Solo habrá una rama común activa a la vez. Cada fase requiere PR, tests
proporcionales y aprobación antes de iniciar la siguiente.

## Decisiones abiertas

### Antes de Fase 1

- [ ] Aprobar esta ADR.
- [ ] Confirmar `requirements-lock.txt` frente a `uv.lock`.
- [ ] Confirmar Typer, Pydantic y PyYAML.
- [x] Verificar si el plan GitHub permite proteger `main` y `develop` siendo
      privado: GitHub devolvió HTTP 403 y exige GitHub Pro o visibilidad
      pública.
- [ ] Elegir entre GitHub Pro o repositorio público después de auditar
      licencias, secretos y materiales. Mantenerlo privado sin protección no
      satisface el contrato final.
- [ ] Proporcionar los usernames de los otros dos integrantes para
      colaboradores y `CODEOWNERS`.

### Antes de Fase 3

- [ ] Validar para cada serie macro el source code, release timestamp, vintage,
      unidad y licencia.
- [ ] Crear ADR para toda serie bloqueada o proxy propuesto.

### Antes de Fase 4

- [ ] Determinar cuál de las tres variantes SEC es canónica.
- [ ] Resolver la discrepancia entre 3.533 × 137 esperada y 3.181 × 24
      encontrada.
- [ ] Decidir si se regeneran las vistas DuckDB o se usa Parquet como fuente
      primaria.
- [ ] Versionar o identificar de forma reproducible el código productor SEC.

### Antes de Fase 8

- [ ] Confirmar disponibilidad de precios PIT.
- [ ] Elegir mediante ADR entre portfolio con membresía histórica y fallback
      XLE/XLU.

## Consecuencias

### Positivas

- Los modelos se desarrollarán contra un contrato único.
- Los datos grandes quedan fuera de GitHub.
- Las discrepancias de datos se detectan antes de programar el adaptador.
- El freeze será reproducible y auditable.

### Costes

- El avance es secuencial hasta `v0.1.0-common-base`.
- Los datos SEC actuales requieren reconciliación.
- El pipeline no puede declarar soporte causal hasta validar fuentes y
  timestamps.
- Los integrantes no pueden comenzar todavía sus modelos.

## Criterio de aprobación

Esta ADR pasa de **Propuesta** a **Aceptada** cuando el responsable:

1. aprueba explícitamente las decisiones de Fase 1;
2. reconoce los bloqueos SEC y macro sin exigir resolverlos en el scaffold;
3. confirma que no se abrirán ramas de modelos antes del freeze.

Tras la aprobación se abrirá únicamente `feature/common-scaffold`.
