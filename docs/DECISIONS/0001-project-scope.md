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

La inspección inicial eligió heurísticamente un Parquet de otro proyecto y lo
describió incorrectamente como candidato principal. La repetición SEC de Fase 0,
guiada por la sección 7.0, localizó y certificó la interfaz correcta sin usar
DuckDB ni sustituir rutas.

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

Raíz y scopes canónicos:

```text
SEC_FUNDAMENTALS_ROOT=C:/Users/dgall/Desktop/TFM_LOCAL/NUEVA TFM/DATA_FUNDAMENTAL_EXTRACTOR
SEC_SCOPE=energy_utilities_sec_fmp_validation_2000_2026
SEC_PIT_SCOPE=sp500_energy_utilities_pit_2000
```

Fuente primaria certificada:

```text
{SEC_FUNDAMENTALS_ROOT}/data/processed/{SEC_SCOPE}/model_interface/
fundamental_features_event_pit.parquet
```

La verificación read-only confirma:

```text
shape=3533x137
available_at_ts=2009-05-07T15:18:40Z..2026-01-23T21:01:25Z
tickers=70
ciks=73
sha256=AC3FAF67AB971AAB49C44C3251B7E044E62F86579B34AF54E6DB1D7BDCAE1EE4
```

El contrato asociado contiene 95 `trainable_feature_columns`, todas presentes
en el schema y sin duplicados. La granularidad contractual es:

```text
[ticker, cik, available_at_ts]
```

Quality gates:

```text
model_interface_validation_report.json:
  status=PASS_WITH_WARNINGS
  model_readiness=ELIGIBLE_WITH_WARNINGS
  n_errors=0

final_certification_report.json:
  status=CERTIFIED
  blocking_failures=[]
```

Universos:

```text
model_eligible_universe_pit.parquet: 81x19, 81 filas elegibles
universe_membership_pit.parquet: 145x30, 133 tickers históricos
membership_scope=sp500_energy_utilities_pit_2000
```

El adaptador futuro deberá:

1. resolver rutas desde entorno/config, nunca por búsqueda heurística;
2. abrir primero Parquet y JSON;
3. validar hashes, shapes, contrato y quality gates;
4. conservar `ticker`, `cik`, `available_at_ts`, membresía y lineage;
5. no modificar, imputar ni winsorizar la capa fuente;
6. tratar DuckDB únicamente como opcional y regenerable.

El archivo previamente detectado queda clasificado y excluido:

```text
C:/Users/dgall/Desktop/Master_MIAX_14/TFM/data/processed/features/
features_fundamental_by_filing.parquet
shape=3181x24
sha256=44ADB78C2AA17B21315705F9F8567BEE86F238A0E1A0F0F910B2D451598716DD
```

Es una tabla legado agregada por filing `10-K`/`10-Q`, ubicada fuera de
`SEC_FUNDAMENTALS_ROOT`. No tiene `available_at_ts`, `event_sequence` ni el
contrato de 95 features, y no puede utilizarse como interfaz model-ready.

El archivo solicitado como `configs/data_sources/sec_fundamentals.yaml` no
existe. El checkout contiene
`configs/data_sources/sec_fundamentals_contract.yaml`, con
`access_mode: read_only` y las rutas correctas. Su nombre canónico debe
confirmarse antes de crear o renombrar configuración.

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
- [ ] Confirmar si el nombre canónico será
      `configs/data_sources/sec_fundamentals_contract.yaml` o
      `configs/data_sources/sec_fundamentals.yaml`; no crear ambos.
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

- [x] Fijar la interfaz SEC canónica por ruta exacta.
- [x] Confirmar 3.533 × 137 y allowlist de 95 features.
- [x] Clasificar y excluir el artefacto legado de 3.181 × 24.
- [x] Fijar Parquet + JSON como fuente primaria y DuckDB como opcional.
- [x] Confirmar universo elegible, membresía PIT y quality gates.
- [ ] Implementar, cuando corresponda a la Fase 4, el adaptador read-only y sus
      tests sin modificar los artefactos certificados.

### Antes de Fase 8

- [ ] Confirmar disponibilidad de precios PIT.
- [ ] Elegir mediante ADR entre portfolio con membresía histórica y fallback
      XLE/XLU.

## Consecuencias

### Positivas

- Los modelos se desarrollarán contra un contrato único.
- Los datos grandes quedan fuera de GitHub.
- La interfaz SEC queda identificada por ruta, contrato y hashes.
- La tabla legado queda explícitamente excluida.
- El freeze será reproducible y auditable.

### Costes

- El avance es secuencial hasta `v0.1.0-common-base`.
- La integración SEC dependerá de rutas externas configuradas localmente.
- El nombre del YAML de contrato debe unificarse antes del scaffold.
- El pipeline no puede declarar soporte causal hasta validar fuentes y
  timestamps.
- Los integrantes no pueden comenzar todavía sus modelos.

## Criterio de aprobación

Esta ADR pasa de **Propuesta** a **Aceptada** cuando el responsable:

1. aprueba explícitamente las decisiones de Fase 1;
2. reconoce los bloqueos SEC y macro sin exigir resolverlos en el scaffold;
3. confirma que no se abrirán ramas de modelos antes del freeze.

Tras la aprobación se abrirá únicamente `feature/common-scaffold`.
