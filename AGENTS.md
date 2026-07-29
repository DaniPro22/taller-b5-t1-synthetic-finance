# AGENTS.md — Base común del Taller B5-T1

> **Uso recomendado:** copia este archivo en la raíz del repositorio y renómbralo a `AGENTS.md`. Codex debe leerlo antes de modificar el proyecto.
>
> **Estado del proyecto:** fase de construcción de la base común. **No implementar todavía los tres modelos generativos avanzados**. La base debe quedar cerrada, probada, documentada y etiquetada antes de que los tres integrantes comiencen sus modelos.

---

## 1. Rol de Codex y misión

Actúa como **arquitecto de software científico, ingeniero de datos financieros point-in-time y MLOps engineer**. Debes construir una base común, reproducible y modular para un taller universitario de generación de datos financieros sintéticos.

El equipo tiene tres integrantes. Cuando la base común esté congelada:

- Integrante A implementará un modelo **Conditional TimeGAN**.
- Integrante B implementará un modelo **Conditional TimeVAE**.
- Integrante C implementará un modelo **CSDI o difusión condicional para series temporales**.
- La base común incluirá un cuarto método simple compartido: **interpolación/benchmarking + ruido calibrado**.

Los cuatro métodos deberán usar exactamente los mismos datos, máscaras, splits, interfaces, restricciones, métricas, modelo financiero downstream y formatos de salida. El objetivo de esta fase es impedir que cada integrante construya su propio pipeline incompatible.

### 1.1 Resultado que debe dejar esta fase

Al terminar, el repositorio debe permitir ejecutar, sin implementar aún los tres modelos avanzados:

```bash
python -m synthfinance.cli doctor
python -m synthfinance.cli build-macro-mvp
python -m synthfinance.cli build-fundamentals-pilot
python -m synthfinance.cli build-benchmark
python -m synthfinance.cli train-generator --model baseline --seed 42
python -m synthfinance.cli generate --model baseline --seed 42
python -m synthfinance.cli train-downstream --generator baseline --mixture 75_25 --seed 11
python -m synthfinance.cli evaluate --model baseline
python -m pytest
```

La ejecución debe generar manifests, datasets procesados, curvas de entrenamiento del baseline/downstream, tablas de métricas y figuras mínimas. Los comandos de modelos avanzados pueden existir como stubs claros, pero deben fallar con un mensaje informativo hasta que cada compañero implemente su módulo.

### 1.2 Condición de parada obligatoria

Cuando se cumplan todos los criterios de aceptación de la sección 23:

1. Crear el tag `v0.1.0-common-base`.
2. Generar `docs/HANDOFF_MODELS.md`.
3. Detener la implementación.
4. No programar TimeGAN, TimeVAE ni difusión hasta recibir autorización explícita del responsable de la base común.

---

## 2. Contexto académico y objetivo experimental

La práctica exige:

1. Definir un problema financiero que pueda beneficiarse de datos sintéticos.
2. Entrenar tres tipos distintos de modelos generativos.
3. Incluir un cuarto modelo simple, por ejemplo datos originales más ruido.
4. Generar datasets con distintos porcentajes de datos reales y sintéticos.
5. Entrenar la misma arquitectura financiera con cada dataset.
6. Analizar cómo cambia el rendimiento según el método generativo y la proporción sintética.
7. Incluir código, optimización, evaluación, curvas de loss, tablas, gráficas, README y presentación PDF.

### 2.1 Problema financiero común

El problema financiero primario será:

> **Predecir la volatilidad realizada futura a 20 sesiones de un portfolio Energy–Utilities point-in-time usando un historial diario de mercado, macro y fundamentales.**

La etiqueta se define como:

\[
RV_{t,t+20}=\sqrt{252\cdot\frac{1}{20}\sum_{j=1}^{20}r_{t+j}^{2}}
\]

El modelo downstream predecirá preferentemente:

\[
y_t=\log(RV_{t,t+20}+\varepsilon)
\]

con `epsilon` configurable y pequeño.

Razones para esta elección:

- existe una verdad diaria observable;
- es más estable que predecir el signo del retorno;
- responde a shocks macro, tipos, petróleo, gas, demanda eléctrica y riesgo de mercado;
- permite comparar real-only frente a real+sintético sin redefinir el objetivo para cada integrante.

El sistema debe quedar diseñado para añadir posteriormente una tarea secundaria de clasificación bajista/neutral/alcista, pero no debe implementarse en la base común salvo que sea trivial y no retrase el MVP.

---

## 3. Principios no negociables

### 3.1 Point-in-time y ausencia de leakage

Toda unión temporal debe cumplir:

```text
source_available_at_ts <= decision_timestamp
```

Nunca usar `period_end`, `reference_date` o el cierre del trimestre como fecha de disponibilidad. Si solo se conoce una fecha y no una hora, asignar conservadoramente el final del día en `America/New_York` y documentar `availability_precision="date_only"`.

### 3.2 No confundir dato sintético con observación real

Una variable mensual o trimestral no tiene necesariamente una verdad diaria observable. El sistema distinguirá siempre:

- `official_value`: observación publicada;
- `last_known_value`: último valor legalmente disponible en esa fecha;
- `synthetic_mean` o `synthetic_q50`: estimación latente diaria;
- `synthetic_q05`, `synthetic_q95`: incertidumbre;
- `is_official_observation`;
- `is_synthetic`;
- `model_id`, `model_version`, `seed` y lineage.

### 3.3 Dos calendarios

Mantener dos calendarios relacionados pero distintos:

1. **Calendario civil diario**: incluye fines de semana y festivos. Se usa para macro, energía, clima, generación eléctrica y trayectorias latentes.
2. **Calendario de sesiones NYSE**: se usa para precios, construcción de etiquetas y modelo downstream.

Las trayectorias macro se generan en calendario civil y se unen al panel financiero con un `asof join` PIT en cada sesión.

### 3.4 Splits cronológicos comunes

Nunca usar `train_test_split` aleatorio en series temporales.

Valores por defecto:

```yaml
train_start: 2009-05-07
train_end: 2018-12-31
validation_start: 2019-01-01
validation_end: 2021-12-31
test_start: 2022-01-01
test_end: 2026-01-23
embargo_sessions: 20
```

Deben estar en configuración, no hardcodeados. El test queda bloqueado para selección final y no se usa para tuning.

### 3.5 Transformaciones fit solo en train

Scalers, winsorización opcional, PCA, imputadores y umbrales se ajustan únicamente con el bloque de train. Guardar parámetros serializados y metadata.

### 3.6 Comparabilidad total

Los integrantes no pueden cambiar unilateralmente:

- variables del MVP;
- fechas de split;
- máscaras;
- ventana;
- seeds oficiales;
- número de trayectorias;
- arquitectura downstream;
- mixture ratios;
- métricas;
- reglas de restricciones;
- formato de outputs.

Cualquier cambio común requiere issue, PR y actualización de versión del contrato de datos.

---

## 4. Alcance de la base común

### 4.1 Debe incluir

- estructura del repositorio;
- entorno Python reproducible;
- configuración centralizada;
- logging y seeds;
- contratos de datos;
- ingesta/normalización de macro;
- adaptación a los Parquet SEC ya existentes;
- calendario civil y de mercado;
- joins PIT;
- feature registry;
- máscaras semanal/mensual/trimestral;
- benchmark con verdad diaria oculta;
- construcción de ventanas idénticas;
- splits cronológicos y embargo;
- transformaciones train-only;
- restricciones de agregación y económicas;
- interfaz abstracta de generadores;
- baseline simple funcional;
- motor de generación y almacenamiento de muestras;
- datasets de mezclas real/sintético;
- modelo downstream común;
- métricas comunes;
- tablas y figuras reproducibles;
- tests anti-leakage;
- CI básica;
- documentación de handoff.

### 4.2 No debe incluir todavía

- implementación completa de TimeGAN;
- implementación completa de TimeVAE;
- implementación completa de CSDI/difusión;
- tuning específico de esos modelos;
- comparación final entre los tres;
- presentación final.

Crear únicamente carpetas, protocolos, stubs, configs de ejemplo y tests de contrato para que los compañeros puedan trabajar sin tocar el núcleo.

---

## 5. Stack tecnológico

Priorizar claridad, Windows y reproducibilidad.

- Python 3.11.
- `pyproject.toml` con instalación editable: `pip install -e .`.
- PyTorch como backend principal.
- pandas, numpy, pyarrow, duckdb.
- scikit-learn.
- matplotlib; seaborn opcional únicamente si ya se usa en el proyecto.
- pydantic para schemas/configs cuando aporte valor.
- PyYAML o OmegaConf para configuración.
- Typer o argparse para CLI.
- pytest.
- ruff para lint/format.
- mypy solo en el núcleo si no frena el desarrollo.
- MLflow no es obligatorio; usar manifests JSON/Parquet y carpetas de runs sencillas. No añadir infraestructura pesada sin necesidad.

No depender de Make para la operación principal, porque el responsable trabaja en Windows. Puede existir un `Makefile` auxiliar, pero todos los flujos deben tener comando Python equivalente.

---

## 6. Estructura obligatoria del repositorio

Crear exactamente esta estructura base, salvo justificación técnica documentada:

```text
taller-b5-t1-synthetic-finance/
├── AGENTS.md
├── README.md
├── LICENSE
├── pyproject.toml
├── requirements-lock.txt              # o uv.lock, elegir uno
├── .env.example
├── .gitignore
├── .pre-commit-config.yaml
├── .github/
│   ├── workflows/ci.yml
│   ├── ISSUE_TEMPLATE/
│   └── pull_request_template.md
├── configs/
│   ├── project.yaml
│   ├── data/
│   │   ├── macro_mvp.yaml
│   │   ├── macro_extended.yaml
│   │   └── fundamentals_pilot.yaml
│   ├── splits/
│   │   └── default.yaml
│   ├── benchmark/
│   │   └── masked_daily.yaml
│   ├── models/
│   │   ├── baseline.yaml
│   │   ├── timegan.yaml
│   │   ├── timevae.yaml
│   │   └── diffusion.yaml
│   ├── downstream/
│   │   └── tcn_rv20.yaml
│   └── mixtures/
│       ├── fixed_total.yaml
│       └── augmentation.yaml
├── data/
│   ├── README.md
│   ├── raw/.gitkeep
│   ├── interim/.gitkeep
│   ├── processed/.gitkeep
│   ├── sample/
│   └── manifests/
├── docs/
│   ├── ARCHITECTURE.md
│   ├── DATA_CONTRACTS.md
│   ├── PIT_AND_LEAKAGE.md
│   ├── EXPERIMENT_PROTOCOL.md
│   ├── CONTRIBUTING.md
│   ├── HANDOFF_MODELS.md
│   └── DECISIONS/
├── notebooks/
│   ├── 00_data_audit.ipynb
│   ├── 01_benchmark_demo.ipynb
│   └── 02_baseline_results.ipynb
├── scripts/
│   ├── bootstrap.ps1
│   ├── bootstrap.sh
│   ├── run_common_pipeline.ps1
│   └── run_common_pipeline.sh
├── src/
│   └── synthfinance/
│       ├── __init__.py
│       ├── cli.py
│       ├── settings.py
│       ├── logging_utils.py
│       ├── reproducibility.py
│       ├── data/
│       │   ├── schemas.py
│       │   ├── registry.py
│       │   ├── calendars.py
│       │   ├── macro_ingest.py
│       │   ├── macro_normalize.py
│       │   ├── fundamentals_adapter.py
│       │   ├── pit.py
│       │   ├── transformations.py
│       │   ├── masking.py
│       │   ├── windows.py
│       │   ├── splits.py
│       │   ├── downstream_dataset.py
│       │   └── validation.py
│       ├── constraints/
│       │   ├── base.py
│       │   ├── aggregation.py
│       │   ├── economic.py
│       │   └── projection.py
│       ├── models/
│       │   ├── base.py
│       │   ├── registry.py
│       │   ├── baseline/
│       │   │   ├── model.py
│       │   │   ├── trainer.py
│       │   │   └── README.md
│       │   ├── timegan/
│       │   │   ├── model.py
│       │   │   ├── trainer.py
│       │   │   └── README.md
│       │   ├── timevae/
│       │   │   ├── model.py
│       │   │   ├── trainer.py
│       │   │   └── README.md
│       │   └── diffusion/
│       │       ├── model.py
│       │       ├── trainer.py
│       │       └── README.md
│       ├── generation/
│       │   ├── sampler.py
│       │   ├── lineage.py
│       │   ├── storage.py
│       │   └── mixtures.py
│       ├── downstream/
│       │   ├── target.py
│       │   ├── portfolio.py
│       │   ├── tcn.py
│       │   ├── trainer.py
│       │   └── evaluation.py
│       ├── metrics/
│       │   ├── reconstruction.py
│       │   ├── temporal.py
│       │   ├── distributional.py
│       │   ├── uncertainty.py
│       │   ├── constraints.py
│       │   ├── utility.py
│       │   └── report.py
│       └── reporting/
│           ├── figures.py
│           ├── tables.py
│           └── report_assets.py
├── tests/
│   ├── conftest.py
│   ├── test_schemas.py
│   ├── test_calendars.py
│   ├── test_pit_join.py
│   ├── test_no_leakage.py
│   ├── test_masking.py
│   ├── test_splits.py
│   ├── test_constraints.py
│   ├── test_model_contract.py
│   ├── test_baseline_smoke.py
│   └── test_cli_smoke.py
└── artifacts/
    ├── runs/.gitkeep
    ├── figures/.gitkeep
    ├── tables/.gitkeep
    └── reports/.gitkeep
```

### 6.1 Datos grandes

No subir a GitHub:

- caché SEC de aproximadamente 25 GB;
- documentos EDGAR;
- Parquet completos si son grandes;
- checkpoints pesados;
- datasets descargables desde fuente pública.

Sí subir:

- scripts de descarga/adaptación;
- configs;
- manifests con hash, filas, columnas y cobertura;
- muestras pequeñas anonimizadas o públicas;
- schemas;
- tablas finales y figuras necesarias;
- checkpoints solo si son pequeños y esenciales.

La `.gitignore` debe cubrir `data/raw/**`, `data/interim/**`, `data/processed/**`, `artifacts/runs/**`, secretos, entornos y notebooks temporales, manteniendo `.gitkeep`, manifests y muestras.

---

## 7. Configuración y rutas


### 7.0 Fuente de verdad local de fundamentales SEC — obligatoria

La información siguiente corrige cualquier descubrimiento automático previo. **Codex no debe buscar “el primer Parquet SEC que encuentre” ni sustituir la interfaz certificada por muestras, tablas legado o archivos de otro proyecto.**

La raíz local real del módulo fundamental de Daniel es:

```text
C:/Users/dgall/Desktop/TFM_LOCAL/NUEVA TFM/DATA_FUNDAMENTAL_EXTRACTOR
```

Los scopes canónicos son:

```text
SEC_SCOPE=energy_utilities_sec_fmp_validation_2000_2026
SEC_PIT_SCOPE=sp500_energy_utilities_pit_2000
```

La configuración canónica de estas rutas y contratos es:

```text
configs/data_sources/sec_fundamentals.yaml
```

La **fuente primaria para integración** es exactamente:

```text
{SEC_FUNDAMENTALS_ROOT}/data/processed/{SEC_SCOPE}/model_interface/fundamental_features_event_pit.parquet
```

Conteo certificado esperado:

```text
rows=3533
columns=137
trainable_feature_columns=95
```

El contrato obligatorio asociado es:

```text
{SEC_FUNDAMENTALS_ROOT}/data/processed/{SEC_SCOPE}/model_interface/model_feature_contract.json
```

El universo elegible obligatorio es:

```text
{SEC_FUNDAMENTALS_ROOT}/data/interim/{SEC_SCOPE}/universe/model_eligible_universe_pit.parquet
```

La membresía histórica PIT Energy/Utilities se encuentra en un scope distinto:

```text
{SEC_FUNDAMENTALS_ROOT}/data/interim/{SEC_PIT_SCOPE}/universe/universe_membership_pit.parquet
```

Los quality gates que deben validarse antes de consumir la interfaz son:

```text
{SEC_FUNDAMENTALS_ROOT}/data/processed/{SEC_SCOPE}/quality/model_interface_validation_report.json
{SEC_FUNDAMENTALS_ROOT}/data/processed/{SEC_SCOPE}/quality/final_certification_report.json
```

Los Parquet contables auxiliares autorizados son:

```text
{SEC_FUNDAMENTALS_ROOT}/data/processed/{SEC_SCOPE}/fundamentals_normalized/fundamentals_quarterly_pit.parquet
{SEC_FUNDAMENTALS_ROOT}/data/processed/{SEC_SCOPE}/fundamentals_normalized/fundamentals_ttm_pit.parquet
{SEC_FUNDAMENTALS_ROOT}/data/processed/{SEC_SCOPE}/fundamentals_normalized/fundamental_ratios_pit.parquet
{SEC_FUNDAMENTALS_ROOT}/data/processed/{SEC_SCOPE}/fundamentals_normalized/fundamental_restatements.parquet
{SEC_FUNDAMENTALS_ROOT}/data/processed/{SEC_SCOPE}/features/features_fundamental_by_filing.parquet
```

Conteos esperados para comprobación:

| Artefacto | Filas esperadas | Rol |
|---|---:|---|
| `fundamental_features_event_pit.parquet` | 3.533 | interfaz principal model-ready |
| `fundamentals_quarterly_pit.parquet` | 75.408 | versiones trimestrales PIT |
| `fundamentals_ttm_pit.parquet` | 50.819 | versiones TTM PIT |
| `fundamental_ratios_pit.parquet` | 17.666 | ratios y crecimientos PIT |
| `fundamental_restatements.parquet` | 31.640 | auditoría de revisiones |
| `features_fundamental_by_filing.parquet` | 4.324 | features por 10-K/10-Q |
| `universe_membership_pit.parquet` | 145 | intervalos históricos PIT |

El archivo que Codex describió como “3.181 filas y 24 columnas” **no es la interfaz principal certificada**. Debe registrarse como artefacto distinto o no identificado hasta conocer su ruta exacta. No puede reemplazar a `fundamental_features_event_pit.parquet`.

#### Política sobre DuckDB

Existe:

```text
{SEC_FUNDAMENTALS_ROOT}/data/processed/{SEC_SCOPE}/sec_fundamentals.duckdb
```

pero sus vistas pueden contener rutas absolutas del entorno donde se creó. Por tanto:

1. no usar DuckDB como dependencia primaria de la base común;
2. leer primero los Parquet y contratos JSON por rutas configuradas;
3. tratar DuckDB como artefacto opcional y regenerable;
4. si se desea usarlo, regenerar sus vistas para el `SEC_FUNDAMENTALS_ROOT` actual;
5. nunca concluir que faltan los datos porque una vista DuckDB tenga una ruta antigua.

#### Variables de entorno locales

Crear un archivo `.env` local no versionado con:

```dotenv
SEC_FUNDAMENTALS_ROOT=C:/Users/dgall/Desktop/TFM_LOCAL/NUEVA TFM/DATA_FUNDAMENTAL_EXTRACTOR
SEC_SCOPE=energy_utilities_sec_fmp_validation_2000_2026
SEC_PIT_SCOPE=sp500_energy_utilities_pit_2000
SEC_MODEL_INTERFACE_PATH=C:/Users/dgall/Desktop/TFM_LOCAL/NUEVA TFM/DATA_FUNDAMENTAL_EXTRACTOR/data/processed/energy_utilities_sec_fmp_validation_2000_2026/model_interface/fundamental_features_event_pit.parquet
SEC_MODEL_CONTRACT_PATH=C:/Users/dgall/Desktop/TFM_LOCAL/NUEVA TFM/DATA_FUNDAMENTAL_EXTRACTOR/data/processed/energy_utilities_sec_fmp_validation_2000_2026/model_interface/model_feature_contract.json
SEC_ELIGIBLE_UNIVERSE_PATH=C:/Users/dgall/Desktop/TFM_LOCAL/NUEVA TFM/DATA_FUNDAMENTAL_EXTRACTOR/data/interim/energy_utilities_sec_fmp_validation_2000_2026/universe/model_eligible_universe_pit.parquet
SEC_MEMBERSHIP_PIT_PATH=C:/Users/dgall/Desktop/TFM_LOCAL/NUEVA TFM/DATA_FUNDAMENTAL_EXTRACTOR/data/interim/sp500_energy_utilities_pit_2000/universe/universe_membership_pit.parquet
SEC_MODEL_QUALITY_PATH=C:/Users/dgall/Desktop/TFM_LOCAL/NUEVA TFM/DATA_FUNDAMENTAL_EXTRACTOR/data/processed/energy_utilities_sec_fmp_validation_2000_2026/quality/model_interface_validation_report.json
SEC_CERTIFICATION_PATH=C:/Users/dgall/Desktop/TFM_LOCAL/NUEVA TFM/DATA_FUNDAMENTAL_EXTRACTOR/data/processed/energy_utilities_sec_fmp_validation_2000_2026/quality/final_certification_report.json
```

No añadir ese `.env` a Git. El repositorio solo debe versionar `.env.example` con placeholders.

#### Regla de verificación de Fase 0

Antes de aprobar la Fase 0, Codex debe:

1. resolver las rutas anteriores sin usar búsqueda heurística;
2. imprimir la ruta absoluta realmente abierta;
3. verificar existencia de los seis artefactos obligatorios;
4. leer metadatos del Parquet principal y confirmar `3533 × 137`;
5. leer `model_feature_contract.json` y confirmar la allowlist entrenable;
6. comprobar que los quality gates son `ELIGIBLE_WITH_WARNINGS` y `CERTIFIED`;
7. confirmar que el adaptador será read-only;
8. actualizar `docs/DISCOVERY_INVENTORY.md` y la ADR con estos datos;
9. detenerse si la ruta exacta no existe, sin sustituirla por otro archivo.


No hardcodear rutas locales. Usar `.env` y configuración.

`.env.example` mínimo:

```dotenv
PROJECT_DATA_ROOT=C:/ruta/al/proyecto/data
SEC_FUNDAMENTALS_ROOT=C:/ruta/al/DATA_FUNDAMENTAL_EXTRACTOR
SEC_SCOPE=energy_utilities_sec_fmp_validation_2000_2026
SEC_PIT_SCOPE=sp500_energy_utilities_pit_2000
SEC_MODEL_INTERFACE_PATH=
SEC_MODEL_CONTRACT_PATH=
SEC_ELIGIBLE_UNIVERSE_PATH=
SEC_MEMBERSHIP_PIT_PATH=
SEC_MODEL_QUALITY_PATH=
SEC_CERTIFICATION_PATH=
SEC_DUCKDB_PATH=
FRED_API_KEY=
EIA_API_KEY=
ARTIFACT_ROOT=C:/ruta/al/proyecto/artifacts
```

`configs/project.yaml` mínimo:

```yaml
project_name: taller-b5-t1-synthetic-finance
contract_version: 0.1.0
seed: 42
timezone: America/New_York
storage_timezone: UTC
calendar_daily: calendar_day
calendar_market: NYSE
float_dtype: float32
fail_on_pit_violation: true
fail_on_schema_violation: true
```

Implementar precedencia clara:

1. argumento CLI;
2. variable de entorno;
3. YAML;
4. default seguro.

El comando `doctor` debe comprobar dependencias, rutas, versiones, permisos, disponibilidad de datos y GPU, sin modificar archivos.

---

## 8. Contratos de datos

Usar formato largo como fuente canónica y tensores/arrays solo como derivado model-ready.

### 8.1 Tabla canónica de observaciones macro

Archivo sugerido: `data/processed/macro/macro_observations_pit.parquet`.

Columnas obligatorias:

```text
series_id                 string
source                    string
source_dataset            string
geo                       string
sector_scope              string
native_frequency          enum[daily, weekly, monthly, quarterly]
variable_type             enum[stock, flow_sum, flow_average, index, rate, price, ratio, count]
reference_start           date
reference_end             date
release_at_ts             datetime64[ns, UTC]
available_at_ts           datetime64[ns, UTC]
vintage_at_ts             datetime64[ns, UTC] nullable
value                      float64
unit                       string
seasonal_adjustment        string nullable
is_revision                bool
revision_number            int nullable
availability_precision     enum[timestamp, date_only, inferred]
quality_flag               string
source_url_or_id           string
raw_hash                   string
run_id                     string
```

Claves lógicas:

```text
(series_id, reference_end, vintage_at_ts, release_at_ts)
```

No deduplicar revisiones silenciosamente.

### 8.2 Tabla de estado macro diario PIT

Archivo sugerido: `data/processed/macro/macro_daily_state_pit.parquet`.

Columnas:

```text
date                       date
series_id                  string
last_known_value           float64 nullable
last_release_at_ts          datetime64[ns, UTC] nullable
days_since_release          int nullable
is_release_day              bool
is_official_observation     bool
official_value              float64 nullable
observed_mask               int8
native_frequency            string
variable_type               string
transform_id                string
split                       enum[train, validation, test]
```

Este archivo no contiene todavía resultados de un modelo concreto.

### 8.3 Tabla de muestras sintéticas diarias

Archivo por run, formato largo:

```text
run_id                     string
model_id                   string
model_version              string
seed                       int
sample_id                  int
series_id                  string
date                       date
synthetic_value_raw        float64
synthetic_value_projected  float64
q05                        float64 nullable
q50                        float64 nullable
q95                        float64 nullable
constraint_violation_raw   float64
constraint_violation_final float64
conditioning_start         date
conditioning_end           date
max_available_at_used      datetime64[ns, UTC]
is_synthetic               bool
lineage_json               string
```

Debe poder demostrarse que `max_available_at_used <= prediction_timestamp` en modo causal.

### 8.4 Adaptador de fundamentales SEC

Aplicar primero la sección **7.0 Fuente de verdad local de fundamentales SEC**. No usar discovery heurístico para elegir archivos. La base existente contiene, entre otros:

- `fundamental_features_event_pit.parquet`: 3.533 eventos, 137 columnas y 95 potenciales features;
- `fundamentals_quarterly_pit.parquet`;
- `fundamentals_ttm_pit.parquet`;
- `fundamental_ratios_pit.parquet`;
- `fundamental_restatements.parquet`;
- `features_fundamental_by_filing.parquet`;
- DuckDB con vistas sobre Parquet.

No reimplementar el descargador SEC. Construir un adaptador read-only que:

1. localice el archivo o vista configurada;
2. valide columnas requeridas;
3. filtre `is_reliable == True` cuando exista;
4. conserve `ticker`, `cik`, `available_at_ts`, `accession_number`, `period_end`, `form`, flags y lineage;
5. normalice nombres a un contrato interno sin destruir columnas originales;
6. genere un manifest de cobertura y nulos;
7. no impute ni winsorice en la capa canónica.

### 8.5 Tabla fundamental canónica larga

Archivo sugerido: `data/processed/fundamentals/fundamental_observations_pit.parquet`.

```text
ticker                     string
cik                        string
sector                     enum[Energy, Utilities]
feature_id                 string
variable_type              enum[stock, flow_sum, flow_average, ratio]
period_start               date nullable
period_end                 date
available_at_ts            datetime64[ns, UTC]
accession_number           string
form                       string
value                      float64
unit                       string
is_reliable                bool
is_restatement             bool
availability_precision     string
source_table               string
lineage_json               string
```

### 8.6 Contrato de ventanas para todos los generadores

Definir dataclasses o estructuras tipadas:

```python
@dataclass(frozen=True)
class WindowBatch:
    values: Tensor              # [batch, time, variables]
    observed_mask: Tensor       # 1 donde el valor se entrega al modelo
    target_mask: Tensor         # 1 donde debe reconstruir/generar
    time_delta: Tensor          # días desde última observación
    dynamic_covariates: Tensor  # anchors/calendario disponibles
    static_covariates: Tensor   # tipo variable, frecuencia, ticker/sector
    dates: list[list[date]]
    series_ids: list[str]
    split: str
    constraint_spec: list[dict]
    metadata: list[dict]
```

Salida común:

```python
@dataclass(frozen=True)
class GeneratedBatch:
    samples: Tensor             # [n_samples, batch, time, variables]
    mean: Tensor                # [batch, time, variables]
    quantiles: dict[float, Tensor]
    raw_samples: Tensor | None
    lineage: list[dict]
```

No permitir que un modelo cambie dimensiones, orden de variables o semántica de máscaras.

---

## 9. Feature registry común

Crear `configs/data/macro_mvp.yaml` y un loader validado. El registry debe incluir:

```yaml
- series_id
- display_name
- source
- source_code
- native_frequency
- variable_type
- sector_scope
- unit
- transform
- inverse_transform
- aggregation_constraint
- bounds
- release_lag_policy
- tier
- enabled
```

### 9.1 MVP macro de baja frecuencia congelado

Usar estas 18 variables como punto de partida común:

#### Semanales — 7

1. Initial Jobless Claims (`ICSA` o equivalente PIT).
2. Commercial crude stocks excluyendo SPR.
3. U.S. crude field production.
4. Refinery utilization.
5. Gasoline stocks.
6. Working natural gas in storage.
7. Oil and gas rig count.

#### Mensuales — 9

1. Core CPI.
2. Energy PPI.
3. Industrial Production.
4. Capacity Utilization.
5. Nonfarm Payrolls.
6. Retail Sales.
7. EIA natural gas production.
8. Retail electricity sales.
9. Average retail electricity price.

#### Trimestrales — 2

1. Real GDP.
2. BEA value added de Energy/Utilities o el mejor proxy sectorial oficial disponible, documentando exactamente la serie usada.

Si una serie no puede descargarse de forma PIT o no dispone de metadata suficiente, no reemplazarla silenciosamente. Marcarla `blocked`, documentar motivo y proponer un proxy en una ADR dentro de `docs/DECISIONS/`.

### 9.2 Anchors diarios comunes — 10 a 12

Mínimo:

- WTI;
- Brent;
- Henry Hub;
- XLE;
- XLU;
- SPY;
- Treasury 2y;
- Treasury 10y;
- VIX;
- broad dollar index;
- EIA-930 load/generation si la cobertura lo permite;
- temperatura/HDD/CDD diario.

Los anchors diarios sirven como covariables condicionantes y como series con verdad conocida para el benchmark enmascarado. No deben sintetizarse en el experimento principal si ya son observables diariamente.

### 9.3 Transformaciones iniciales

- Precios/ETFs/índices de commodities: log-retorno o diferencia logarítmica.
- Yields y spreads: diferencia diaria; nivel opcional como canal separado.
- Tasas acotadas: nivel y cambio, con bounds.
- Stocks físicos: nivel, cambio y desviación estacional, pero mantener nivel para restricciones.
- Flujos: crecimiento o diferencia, conservando escala original para proyección.
- Índices mensuales: MoM/YoY derivados solo con vintages disponibles.
- Calendario: sin/cos de día de año, día de semana, mes, festivo, estación.

Todo transform debe tener `fit`, `transform`, `inverse_transform`, persistencia y test de round-trip.

---

## 10. Piloto común de fundamentales

El objetivo no es usar las 95 features ni los 70 tickers en la primera fase. Construir un piloto que demuestre que la arquitectura común soporta fundamentales.

### 10.1 Selección de empresas

Seleccionar automáticamente 8–12 empresas, equilibradas entre Energy y Utilities, usando criterios reproducibles:

- `is_reliable == True`;
- cobertura desde 2012 o antes, si es posible;
- número suficiente de 10-Q/10-K;
- pocas discontinuidades de CIK;
- sin conflictos sectoriales;
- no usar BR;
- evitar identidades sin eventos fiables;
- maximizar cobertura conjunta de features.

Crear `data/manifests/fundamentals_pilot_universe.csv` con scores y motivo de selección. Congelar la lista al cerrar la base.

Candidatos orientativos, únicamente si pasan los filtros: XOM, CVX, COP, EOG, NEE, DUK, SO, AEP. No asumir que deben entrar.

### 10.2 Variables fundamentales piloto

Prioridad:

#### Stocks

- assets;
- liabilities;
- equity;
- cash;
- long_term_debt;
- current_assets;
- current_liabilities.

#### Flujos

- revenue;
- net_income;
- operating_income;
- operating_cash_flow;
- capex;
- free_cash_flow.

Para el MVP usar como máximo 10–12 magnitudes con mejor cobertura. No generar ratios de manera independiente cuando pueden recalcularse desde componentes. Ratios y crecimientos se usan como covariables o se recalculan después de proyectar constraints.

### 10.3 Dos modos fundamentales

Implementar el contrato, no necesariamente resultados completos de modelos avanzados:

#### `bridge_reconstruction`

Reconstruye una trayectoria entre dos filings conocidos. Puede usar ambos endpoints y se utiliza para validar coherencia y reconstrucción. Debe marcarse como retrospectivo y no puede entrar en un backtest causal.

#### `causal_nowcast`

En cada fecha solo puede usar filings y covariables disponibles hasta ese instante. No puede usar el siguiente filing como condición. La futura observación se usa únicamente como etiqueta de evaluación cuando finalmente se publica.

Los modos deben tener datasets, flags y carpetas de resultados distintas. Un test debe impedir mezclar outputs de `bridge_reconstruction` con el downstream causal.

### 10.4 Semántica stock/flujo

- Stocks: generar niveles o incrementos cuya proyección respete endpoints conocidos.
- Flujos trimestrales: preferir incrementos diarios no negativos cuando la semántica lo exija; la suma/agrupación del periodo debe coincidir con el total publicado en modo bridge.
- Flujos que pueden ser negativos: no imponer positividad.
- Ratios: recalcular desde componentes proyectados.

---

## 11. Benchmark con verdad diaria conocida

Esta es la pieza científica central de la base común.

### 11.1 Objetivo

Como no existe verdad diaria para CPI o GDP, evaluar primero los generadores sobre series realmente diarias a las que se aplica una máscara artificial semanal, mensual o trimestral.

### 11.2 Procedimiento

1. Tomar anchors diarios transformados.
2. Construir ventanas comunes de 90 días, stride 5 por defecto.
3. Aplicar tres escenarios de máscara:
   - `pseudo_weekly`;
   - `pseudo_monthly`;
   - `pseudo_quarterly`.
4. Mantener algunos puntos observados según calendario de frecuencia.
5. Ocultar el resto mediante `target_mask`.
6. Dar al modelo:
   - valores observados;
   - máscara;
   - delta temporal;
   - calendario;
   - anchors no enmascarados permitidos;
   - tipo/frecuencia de serie;
   - régimen calculado solo con pasado.
7. Generar K trayectorias.
8. Comparar contra la trayectoria real oculta.

Formalmente:

\[
x_{miss}\sim p_\theta(x_{miss}\mid x_{obs},M,C)
\]

### 11.3 Máscaras deterministas y auditables

La máscara debe ser reproducible con seed y guardar:

- escenario;
- regla;
- fechas observadas;
- fechas ocultas;
- seed;
- hash de la ventana;
- split.

Las máscaras de test se congelan en un manifest y no se regeneran durante tuning.

### 11.4 Ventanas

Configuración por defecto:

```yaml
window_length_days: 90
stride_days: 5
minimum_observed_points: 2
mask_scenarios: [pseudo_weekly, pseudo_monthly, pseudo_quarterly]
n_samples_validation: 50
n_samples_test: 100
```

No permitir que un modelo cambie la ventana sin crear un experimento separado y claramente etiquetado.

---

## 12. Restricciones económicas y de agregación

Cada serie tiene un operador de agregación `A` y una observación oficial `y`. La salida proyectada debe respetar:

\[
Ax=y
\]

Una proyección lineal básica puede expresarse como:

\[
x^*=\hat{x}+A^T(AA^T)^{-1}(y-A\hat{x})
\]

Implementar una API común con tolerancias y casos especiales.

### 12.1 Tipos

| Tipo | Ejemplos | Restricción |
|---|---|---|
| Stock | inventarios, efectivo, deuda, gas almacenado | endpoint o fecha de referencia exacta |
| Flow sum | ingresos, ventas, generación, producción total | suma diaria igual al total de periodo |
| Flow average | producción Mb/d, utilization media | promedio diario igual al valor oficial |
| Index/rate | CPI, IP, capacity utilization, unemployment | escala, bounds y regla de referencia |
| Price | electricidad, commodity index | positividad y promedio/endpoint según metadata |
| Ratio | margen, current ratio | recalcular desde componentes cuando sea posible |
| Shares | mix de generación | cada componente ≥0 y suma = 1 |

### 12.2 Pipeline de proyección

1. sample raw;
2. inverse transform;
3. aplicar bounds físicos;
4. aplicar restricciones de agregación;
5. recalcular derivados;
6. medir residual de constraint;
7. rechazar o marcar si excede tolerancia;
8. guardar raw y projected para auditoría.

No ocultar violaciones mediante clipping silencioso.

---

## 13. Interfaz obligatoria de modelos generativos

Definir en `src/synthfinance/models/base.py` una interfaz abstracta estable:

```python
class BaseSyntheticGenerator(ABC):
    model_id: str
    contract_version: str

    @abstractmethod
    def fit(
        self,
        train_data: WindowDataset,
        validation_data: WindowDataset,
        run_context: RunContext,
    ) -> TrainingResult:
        ...

    @abstractmethod
    def sample(
        self,
        batch: WindowBatch,
        n_samples: int,
        seed: int,
    ) -> GeneratedBatch:
        ...

    @abstractmethod
    def save(self, path: Path) -> None:
        ...

    @classmethod
    @abstractmethod
    def load(cls, path: Path) -> "BaseSyntheticGenerator":
        ...

    @abstractmethod
    def training_curves(self) -> pd.DataFrame:
        ...
```

### 13.1 TrainingResult mínimo

```text
run_id
model_id
best_epoch
best_validation_metric
history_path
checkpoint_path
config_hash
data_manifest_hash
git_commit
started_at
finished_at
status
warnings
```

### 13.2 Registro de modelos

`models/registry.py` debe mapear:

```text
baseline -> BaselineNoiseGenerator
timegan -> stub o implementación futura
timevae -> stub o implementación futura
diffusion -> stub o implementación futura
```

Los stubs deben lanzar `NotImplementedError` con instrucciones exactas de carpeta, contrato y tests a completar, no errores de importación confusos.

### 13.3 Prohibiciones para módulos de compañeros

Un módulo de modelo no puede:

- descargar datos;
- redefinir splits;
- recalcular masks;
- cambiar scaler;
- editar el downstream;
- escribir fuera de su run directory;
- usar datos de test durante fit;
- saltarse la proyección de constraints;
- devolver un formato propio.

---

## 14. Baseline simple compartido

Implementar un baseline válido para el enunciado y útil como control.

### 14.1 Comportamiento

Combinar, según variable:

1. interpolación causal o bridge según modo;
2. patrón estacional calculado en train;
3. residuos bootstrap o ruido gaussiano/multivariante calibrado con train;
4. correlación opcional mediante covarianza shrinkage;
5. proyección a constraints.

No usar el futuro en `causal_nowcast`.

### 14.2 Variantes configurables

```yaml
method: interpolation_plus_noise
interpolation: linear               # bridge only
causal_state: last_observation      # causal mode
noise_distribution: gaussian
noise_scale: residual_std_train
preserve_cross_correlation: true
covariance_estimator: ledoit_wolf
seasonality: day_of_year
n_samples: 100
```

### 14.3 Curvas de entrenamiento

Como el baseline puede no tener epochs, generar una curva de calibración o log de optimización con:

- estimación de escala;
- validation reconstruction error por candidato de `noise_scale`;
- mejor hiperparámetro;
- convergencia de búsqueda.

Debe producir una figura comparable y explicar en README que no es una loss neuronal.

---

## 15. Modelo downstream común

Usar una arquitectura compacta y fija: **Temporal Convolutional Network pequeña** o 1D CNN causal, configurada en `tcn_rv20.yaml`.

### 15.1 Input

Ventana de 60 sesiones con:

- retornos/volatilidad de XLE, XLU, SPY o portfolio común;
- anchors de mercado;
- estado macro PIT;
- canales sintéticos seleccionados;
- `days_since_release`;
- máscaras real/sintético;
- incertidumbre q05/q50/q95 o width;
- fundamentales PIT y staleness, si el experimento fundamental está activo.

No mezclar la mediana sintética con dato observado sin flag.

### 15.2 Arquitectura fija

Configuración orientativa:

```yaml
lookback_sessions: 60
horizon_sessions: 20
target: log_realized_volatility
architecture: tcn
channels: [32, 32]
kernel_size: 3
dropout: 0.15
head_hidden: 32
loss: huber
optimizer: adamw
learning_rate: 0.001
weight_decay: 0.0001
batch_size: 128
max_epochs: 100
early_stopping_patience: 12
seeds: [11, 22, 33, 44, 55]
```

La base puede ajustar dimensiones automáticamente al número de features, pero no la arquitectura por generador.

### 15.3 Portfolio y universo

Preferencia:

- portfolio sectorial igual ponderado Energy–Utilities con membresía PIT;
- si los precios/membresía no están listos, dos proxies transparentes XLE y XLU y un target agregado definido por configuración.

Guardar el método exacto en manifest. No usar constituyentes actuales para fechas históricas si se construye un portfolio de acciones.

### 15.4 Real-only baseline

Antes de usar datos sintéticos, entrenar una versión `real_only` que establece la referencia. Ningún modelo generativo puede considerarse útil si solo mejora train y empeora test.

---

## 16. Mezclas real/sintético

Implementar dos protocolos, con uno primario.

### 16.1 Primario: tamaño total fijo

Mantener constante el número total de muestras para aislar calidad de composición:

```yaml
mixtures:
  - id: 100_0
    real_pct: 100
    synthetic_pct: 0
  - id: 75_25
    real_pct: 75
    synthetic_pct: 25
  - id: 50_50
    real_pct: 50
    synthetic_pct: 50
  - id: 25_75
    real_pct: 25
    synthetic_pct: 75
  - id: 10_90
    real_pct: 10
    synthetic_pct: 90
```

### 16.2 Secundario: augmentación

Mantener todos los reales y añadir sintéticos:

```yaml
augmentation_ratios: [0.25, 0.50, 1.00]
```

### 16.3 Reglas

- Solo mezclar train.
- Validation y test siempre reales y congelados.
- No duplicar sintéticos idénticos.
- Guardar `source_sample_id`, `generator_run_id`, `sample_id` y peso.
- Sampling reproducible por seed.
- Mismo número de epochs/early stopping y arquitectura downstream.

---

## 17. Métricas comunes

### 17.1 Reconstrucción

- MAE;
- RMSE;
- sMAPE cuando tenga sentido;
- error normalizado por IQR de train;
- endpoint/aggregate error antes y después de proyección.

### 17.2 Temporal

- error de ACF por lags 1–20;
- error de volatilidad/variación;
- error de cross-correlation;
- error de espectro o periodograma opcional;
- preservación de estacionalidad.

### 17.3 Distribucional

- Wasserstein 1D por variable;
- KS como diagnóstico, no como único criterio;
- media, desviación, skew, kurtosis y cuantiles;
- cobertura de colas.

### 17.4 Incertidumbre

- cobertura empírica de q05–q95;
- anchura media del intervalo;
- calibration error;
- CRPS opcional si se implementa correctamente.

### 17.5 Diversidad

- distancia media entre muestras;
- effective sample size aproximado;
- duplicate rate;
- mode collapse diagnostics.

### 17.6 Constraints

- porcentaje de trayectorias con violación raw;
- magnitud media y máxima;
- porcentaje de violación final;
- coste de proyección.

### 17.7 Utilidad downstream

- MAE/RMSE en log-vol;
- MAE/RMSE tras volver a escala de volatilidad;
- R² out-of-sample;
- Spearman entre predicción y verdad;
- performance por régimen;
- media y desviación sobre 5 seeds;
- bootstrap CI de la diferencia frente a real-only.

### 17.8 TSTR/TRTS

Soportar:

- Train Synthetic, Test Real;
- Train Real, Test Synthetic;

como diagnóstico adicional. No reemplazan el test real del downstream.

---

## 18. XAI y auditabilidad en la base

XAI es core, no un gráfico final.

### 18.1 Lineage de cada valor sintético

Guardar:

- modelo y versión;
- seed y sample;
- ventana de condicionamiento;
- fechas observadas usadas;
- máximo `available_at_ts` usado;
- staleness;
- transformación;
- proyección aplicada;
- violación raw/final;
- hash de config/datos/código.

### 18.2 Explicabilidad del downstream

La base debe incluir hooks, aunque el análisis final se haga después:

- permutation importance sobre test;
- Integrated Gradients para TCN;
- sensibilidad por grupos: market, macro, Energy, Utilities, fundamentals, uncertainty;
- comparación de importancias real-only vs real+sintético;
- ablation de features sintéticas;
- counterfactuals controlados, por ejemplo shock de WTI, yield, gas storage o load.

No calcular SHAP sobre miles de features sin una pregunta. Mantener grupos y muestras reproducibles.

---

## 19. Outputs y convención de runs

Cada run debe vivir en:

```text
artifacts/runs/{stage}/{model_id}/{run_id}/
```

Ejemplo:

```text
artifacts/runs/generator/baseline/20260729T120000Z_ab12cd34/
├── config_resolved.yaml
├── data_manifest.json
├── environment.json
├── git.json
├── run_summary.json
├── history.parquet
├── checkpoint/
├── samples/
├── metrics/
├── figures/
└── logs/
```

`run_id` debe ser determinista o trazable y no depender solo del timestamp. Incluir hash corto de config+data.

### 19.1 Tablas maestras

Generar:

- `artifacts/tables/data_quality.csv`;
- `artifacts/tables/generator_metrics.csv`;
- `artifacts/tables/downstream_metrics.csv`;
- `artifacts/tables/constraint_metrics.csv`;
- `artifacts/tables/run_registry.parquet`.

### 19.2 Figuras mínimas

- cobertura temporal por variable;
- calendario de releases;
- ejemplo de máscara;
- real vs observado vs sintético con intervalos;
- loss/calibration curve;
- ACF real vs sintética;
- distribution comparison;
- constraint violation before/after;
- downstream loss;
- downstream performance por mixture.

Todas deben generarse desde código, sin edición manual.

---

## 20. CLI común

Diseñar subcomandos claros:

```text
doctor
validate-config
build-calendars
build-macro-mvp
build-fundamentals-pilot
build-benchmark
train-generator
sample-generator
generate
build-mixtures
build-downstream-dataset
train-downstream
evaluate
make-figures
make-tables
reproduce-common
```

Ejemplos:

```bash
python -m synthfinance.cli build-benchmark \
  --config configs/benchmark/masked_daily.yaml

python -m synthfinance.cli train-generator \
  --model baseline \
  --config configs/models/baseline.yaml \
  --seed 42

python -m synthfinance.cli train-generator --model timegan --seed 42
# Antes del handoff debe responder que el modelo aún no está implementado.
```

Cada comando debe tener `--help`, logging, exit code correcto, dry-run cuando sea útil y un manifest de salida.

---

## 21. Tests obligatorios

### 21.1 PIT y leakage

- ningún `available_at_ts` posterior a decision time;
- scaler fit solo en train;
- masks de test no usadas durante fit;
- embargo de 20 sesiones entre samples solapados;
- ningún futuro en `causal_nowcast`;
- bridge outputs no admitidos en downstream causal;
- no join por `period_end`.

### 21.2 Datos

- schemas y dtypes;
- claves únicas;
- timezone UTC;
- orden cronológico;
- transform/inverse round-trip;
- stock/flow registry completo;
- no inf/NaN inesperados tras model-ready;
- nulos documentados, no borrados silenciosamente.

### 21.3 Model contract

Crear un dataset sintético pequeño en fixtures. El mismo test debe ejecutarse sobre cada modelo registrado:

- `fit` devuelve TrainingResult;
- `sample` devuelve shape correcta;
- reproducibilidad con seed;
- save/load conserva output dentro de tolerancia;
- no escribe fuera de run dir;
- cuantiles ordenados;
- lineage presente.

Los stubs de modelos avanzados pueden estar excluidos hasta que su branch los implemente, pero el test debe quedar listo.

### 21.4 Constraints

- stock endpoint exacto;
- flow sum exacta;
- flow average exacta;
- shares suman 1;
- bounds;
- proyección idempotente dentro de tolerancia.

### 21.5 Smoke tests

Con datos toy, todo el pipeline común debe terminar en pocos minutos en CPU.

---

## 22. GitHub y coordinación de los tres integrantes

### 22.1 Branches

- `main`: siempre estable, protegida.
- `develop`: integración.
- `feature/common-*`: solo durante creación de base.
- `model/timegan`.
- `model/timevae`.
- `model/diffusion`.
- `analysis/final-report`.

### 22.2 Freeze

Antes de repartir modelos:

1. merge de base a `main`;
2. CI verde;
3. tag `v0.1.0-common-base`;
4. publicar data contract version `0.1.0`;
5. cada compañero crea su branch desde ese tag;
6. prohibir cambios incompatibles en `src/synthfinance/data`, `constraints`, `downstream` y `metrics` sin PR transversal.

### 22.3 Ownership

Crear `CODEOWNERS` orientativo:

```text
/src/synthfinance/data/            @responsable-base
/src/synthfinance/constraints/     @responsable-base
/src/synthfinance/downstream/      @responsable-base
/src/synthfinance/metrics/         @responsable-base
/src/synthfinance/models/timegan/  @integrante-timegan
/src/synthfinance/models/timevae/  @integrante-timevae
/src/synthfinance/models/diffusion/ @integrante-diffusion
```

Sustituir placeholders por usuarios reales antes del handoff.

### 22.4 Reglas de PR

Toda PR de modelo debe incluir:

- test de contrato;
- config;
- README específico;
- smoke run;
- loss curves;
- checkpoint policy;
- ejemplos de generación;
- no cambios de datos comunes;
- lista de seeds;
- límites conocidos.

### 22.5 Commits sugeridos para la base

1. `chore: initialize reproducible project scaffold`
2. `feat: add common data contracts and configuration`
3. `feat: add PIT calendars and temporal joins`
4. `feat: add macro registry and MVP adapters`
5. `feat: add SEC fundamentals adapter and pilot selector`
6. `feat: add masking benchmark and chronological splits`
7. `feat: add constraints and projection engine`
8. `feat: add generator protocol and baseline model`
9. `feat: add downstream TCN and mixture builder`
10. `feat: add shared metrics reporting and figures`
11. `test: add leakage and end-to-end smoke suite`
12. `docs: add model handoff and freeze common base`

---

## 23. Definition of Done de la base común

No declarar terminada la fase hasta cumplir todo:

### Repositorio

- [ ] Estructura creada y documentada.
- [ ] Instalación limpia en Windows con `pip install -e .`.
- [ ] CI ejecuta lint y pytest.
- [ ] `.env.example`, `.gitignore`, licencia y contributing.

### Datos

- [ ] Calendario civil y NYSE.
- [ ] Contrato macro PIT validado.
- [ ] Registry MVP congelado o variables bloqueadas justificadas.
- [ ] Adaptador SEC read-only funcionando.
- [ ] Universo fundamental piloto generado por reglas.
- [ ] Manifests con cobertura, hash y calidad.

### Benchmark

- [ ] Ventanas 90/stride 5.
- [ ] Máscaras W/M/Q reproducibles.
- [ ] Splits cronológicos y embargo.
- [ ] Scalers train-only.
- [ ] Dataset toy y sample GitHub-friendly.

### Modelos

- [ ] Interfaz abstracta estable.
- [ ] Baseline simple funcional.
- [ ] Stubs claros de TimeGAN, TimeVAE y difusión.
- [ ] Contract tests preparados.

### Constraints

- [ ] Stock, flow sum, flow average, bounds y shares.
- [ ] Métricas raw/final.
- [ ] Tests de proyección.

### Downstream

- [ ] Target RV20.
- [ ] Dataset real-only.
- [ ] TCN común.
- [ ] Mixtures fixed-total.
- [ ] Validation/test siempre reales.

### Resultados comunes

- [ ] Baseline genera trayectorias y quantiles.
- [ ] Downstream real-only y baseline+synthetic se ejecutan.
- [ ] Curvas y tablas se generan desde código.
- [ ] Run registry y lineage completos.

### Seguridad científica

- [ ] Todos los tests anti-leakage pasan.
- [ ] Bridge y causal separados.
- [ ] Dato oficial y sintético nunca se confunden.
- [ ] No se usa test para tuning.

### Handoff

- [ ] `docs/HANDOFF_MODELS.md` explica exactamente cómo implementar un modelo.
- [ ] Cada modelo tiene carpeta y config.
- [ ] Tag `v0.1.0-common-base` creado.
- [ ] Codex se detiene y solicita autorización antes de implementar modelos avanzados.

---

## 24. Plan de ejecución para Codex

Trabajar en fases pequeñas. Al inicio de cada fase:

1. inspeccionar el repo;
2. describir brevemente qué se modificará;
3. listar riesgos;
4. implementar;
5. ejecutar tests;
6. resumir archivos cambiados y comandos.

### Fase 0 — Descubrimiento

- Inspeccionar archivos existentes.
- No borrar código del profesor.
- Resolver y verificar las rutas SEC exactas definidas en la sección 7.0; no sustituirlas por archivos descubiertos heurísticamente.
- Crear `docs/DECISIONS/0001-project-scope.md`.
- Proponer plan y esperar confirmación si encuentra incompatibilidades graves.

### Fase 1 — Scaffold y entorno

- Crear package, config, CLI, logging, seeds, CI y tests mínimos.
- `doctor` y `validate-config`.

### Fase 2 — Contratos y calendarios

- Schemas, calendars, PIT join, splits, tests de leakage.

### Fase 3 — Macro MVP

- Registry, adapters, normalización, manifest y auditoría.
- No descargar 50 variables si el MVP no pasa.

### Fase 4 — Fundamentales

- Adaptador a outputs SEC existentes.
- Selector de universo y tabla larga canónica.
- No modificar datos SEC originales.

### Fase 5 — Benchmark

- Transformaciones, ventanas, máscaras, frozen test manifest.

### Fase 6 — Constraints

- API, proyección, tests.

### Fase 7 — Model protocol y baseline

- Interfaz, registry, stubs y baseline.

### Fase 8 — Downstream y mixtures

- Target, portfolio/proxy, TCN, real-only y mixtures.

### Fase 9 — Métricas y reporting

- Tabla maestra, figuras, run registry.

### Fase 10 — Reproducibilidad y handoff

- Pipeline end-to-end toy y MVP.
- Documentación.
- Tag de freeze.
- Detenerse.

---

## 25. Documento de handoff que debe generar Codex

`docs/HANDOFF_MODELS.md` debe contener para cada compañero:

1. checkout desde `v0.1.0-common-base`;
2. branch que debe crear;
3. carpeta que puede modificar;
4. interfaz exacta;
5. comando de smoke test;
6. comando de entrenamiento;
7. outputs esperados;
8. tests obligatorios;
9. reglas de PR;
10. cosas que no puede cambiar;
11. cómo ejecutar macro y fundamentales con el mismo modelo;
12. cómo registrar hiperparámetros y loss curves.

Ejemplo de flujo:

```bash
git checkout v0.1.0-common-base
git checkout -b model/timegan
pip install -e .
python -m pytest tests/test_model_contract.py -k timegan
python -m synthfinance.cli train-generator --model timegan --seed 42 --smoke
```

---

## 26. Criterios de calidad de código

- funciones pequeñas y tipadas en núcleo;
- docstrings donde la semántica financiera no sea obvia;
- no duplicar lógica entre modelos;
- no dejar lógica crítica solo en notebooks;
- no usar variables globales mutables;
- no guardar secrets;
- errores accionables;
- logging estructurado;
- paths con `pathlib`;
- timestamps timezone-aware;
- operaciones deterministas cuando sea posible;
- seeds de Python, NumPy y PyTorch;
- guardar versión de Python y paquetes por run;
- README con comandos copiables.

---

## 27. Decisiones científicas que no debe tomar Codex en silencio

Si aparece cualquiera de estas situaciones, crear una ADR y pedir decisión:

- una variable no tiene release timestamp/vintage defendible;
- una serie cambió metodología o código;
- una frecuencia/semántica de agregación es ambigua;
- el calendario de publicación no puede reconstruirse;
- el piloto fundamental tiene cobertura insuficiente;
- los precios PIT del universo no están disponibles;
- se propone cambiar target, splits o window;
- una librería impone licencia problemática;
- el pipeline requiere datos privados no reproducibles;
- una decisión cambia el contrato común.

No inventar timestamps, CIK, periodos, unidades o reglas contables.

---

## 28. Salida final que debe mostrar Codex al responsable

Al completar la base común, entregar un resumen con:

1. árbol final;
2. comandos exactos desde cero;
3. tests y resultados;
4. variables disponibles/bloqueadas;
5. cobertura macro y fundamental;
6. hashes de manifests;
7. ejemplo de output baseline;
8. ejemplo de downstream real-only y mixture;
9. problemas pendientes;
10. enlace/tag de freeze;
11. instrucciones para los compañeros;
12. confirmación explícita de que no se han implementado los modelos avanzados.

La última línea debe ser:

> **Base común preparada. Esperando autorización para abrir las ramas de TimeGAN, TimeVAE y difusión.**

---

## 29. Primer prompt que debe recibir Codex después de añadir este archivo

Usar este mensaje en VS Code:

```text
Lee AGENTS.md completo y trata sus decisiones como requisitos del proyecto. Inspecciona el repositorio y los archivos disponibles, pero no implementes todavía TimeGAN, TimeVAE ni difusión. Empieza por la Fase 0: inventario del repositorio, riesgos, propuesta de árbol final y ADR 0001. No borres notebooks ni datos existentes. Después, dame un plan de implementación por commits y espera mi aprobación antes de comenzar la Fase 1.
```

Cuando se apruebe la Fase 1:

```text
Ejecuta únicamente la Fase 1 de AGENTS.md. Crea el scaffold reproducible, configuración, CLI mínima, logging, seeds, doctor, validate-config, CI y tests básicos. No avances a la Fase 2. Al terminar, ejecuta los tests y resume cada archivo creado o modificado.
```

Repetir fase a fase. No pedir a Codex que implemente toda la base en una única ejecución larga.

---

## 30. Resumen ejecutivo

La base común no es un notebook compartido. Es un **contrato experimental versionado** que fija:

- qué datos entran;
- cuándo estaban disponibles;
- cómo se transforman;
- cómo se ocultan para el benchmark;
- qué ve cada generador;
- qué debe devolver;
- cómo se proyectan restricciones;
- cómo se generan mixtures;
- qué arquitectura financiera se usa;
- qué métricas se reportan;
- dónde se guardan outputs;
- y qué puede modificar cada compañero.

El trabajo de los tres empieza solo después de que este contrato pase tests y quede congelado. Así, al integrar las tres ramas, la comparación será directa y no habrá que reconstruir tres pipelines incompatibles.
