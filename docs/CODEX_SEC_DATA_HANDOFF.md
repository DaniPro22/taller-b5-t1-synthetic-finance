# Handoff a Codex — rutas correctas de fundamentales SEC

## 1. Corrección inmediata de la Fase 0

La conclusión previa de que «el Parquet SEC disponible tiene 3.181 filas y 24 columnas» no identifica la interfaz fundamental certificada. Ese archivo puede ser una muestra, una tabla legado o un artefacto de otro directorio, pero **no debe usarse como sustituto**.

Antes de iniciar la Fase 1, vuelve a ejecutar la parte SEC de la Fase 0 utilizando las rutas exactas de este documento. Actualiza:

- `docs/DISCOVERY_INVENTORY.md`;
- `docs/DECISIONS/0001-project-scope.md`;
- la PR draft de descubrimiento.

No abras `feature/common-scaffold` hasta terminar esta corrección.

## 2. Raíz y scopes reales

```text
SEC_FUNDAMENTALS_ROOT=C:/Users/dgall/Desktop/TFM_LOCAL/NUEVA TFM/DATA_FUNDAMENTAL_EXTRACTOR
SEC_SCOPE=energy_utilities_sec_fmp_validation_2000_2026
SEC_PIT_SCOPE=sp500_energy_utilities_pit_2000
```

La configuración canónica versionada es:

```text
configs/data_sources/sec_fundamentals.yaml
```

La carpeta contiene espacios. Usa `pathlib.Path`, variables de entorno y argumentos correctamente escapados. No concatenes rutas manualmente con strings.

## 3. Seis artefactos obligatorios

### 3.1 Interfaz principal model-ready

```text
C:/Users/dgall/Desktop/TFM_LOCAL/NUEVA TFM/DATA_FUNDAMENTAL_EXTRACTOR/data/processed/energy_utilities_sec_fmp_validation_2000_2026/model_interface/fundamental_features_event_pit.parquet
```

Esperado:

```text
3.533 filas
137 columnas
70 tickers efectivos aproximadamente
95 columnas candidatas autorizadas por contrato
```

### 3.2 Contrato de features

```text
C:/Users/dgall/Desktop/TFM_LOCAL/NUEVA TFM/DATA_FUNDAMENTAL_EXTRACTOR/data/processed/energy_utilities_sec_fmp_validation_2000_2026/model_interface/model_feature_contract.json
```

Este JSON, no una inferencia por nombres de columnas, define `trainable_feature_columns`, roles, granularidad y reglas de join.

### 3.3 Universo elegible PIT

```text
C:/Users/dgall/Desktop/TFM_LOCAL/NUEVA TFM/DATA_FUNDAMENTAL_EXTRACTOR/data/interim/energy_utilities_sec_fmp_validation_2000_2026/universe/model_eligible_universe_pit.parquet
```

### 3.4 Membresía histórica PIT

```text
C:/Users/dgall/Desktop/TFM_LOCAL/NUEVA TFM/DATA_FUNDAMENTAL_EXTRACTOR/data/interim/sp500_energy_utilities_pit_2000/universe/universe_membership_pit.parquet
```

Esperado: 145 intervalos para 133 tickers históricos Energy/Utilities.

### 3.5 Quality gate model-ready

```text
C:/Users/dgall/Desktop/TFM_LOCAL/NUEVA TFM/DATA_FUNDAMENTAL_EXTRACTOR/data/processed/energy_utilities_sec_fmp_validation_2000_2026/quality/model_interface_validation_report.json
```

Esperado: `ELIGIBLE_WITH_WARNINGS`, cero errores.

### 3.6 Certificación final

```text
C:/Users/dgall/Desktop/TFM_LOCAL/NUEVA TFM/DATA_FUNDAMENTAL_EXTRACTOR/data/processed/energy_utilities_sec_fmp_validation_2000_2026/quality/final_certification_report.json
```

Esperado: `CERTIFIED`.

## 4. Tablas auxiliares autorizadas

```text
.../fundamentals_normalized/fundamentals_quarterly_pit.parquet      # 75.408 filas
.../fundamentals_normalized/fundamentals_ttm_pit.parquet            # 50.819 filas
.../fundamentals_normalized/fundamental_ratios_pit.parquet           # 17.666 filas
.../fundamentals_normalized/fundamental_restatements.parquet         # 31.640 filas
.../features/features_fundamental_by_filing.parquet                  # 4.324 filas
```

No usar como features predictivas:

```text
source_validation/sec_fmp_comparison.parquet
source_validation/sec_fmp_discrepancies.parquet
```

Son tablas de auditoría.

## 5. DuckDB no es la fuente primaria

Existe:

```text
.../data/processed/energy_utilities_sec_fmp_validation_2000_2026/sec_fundamentals.duckdb
```

Sus vistas pueden contener rutas absolutas antiguas. Por ello:

- el adaptador común debe leer Parquet + JSON;
- DuckDB es opcional y regenerable;
- una vista rota no demuestra que falten los Parquet;
- no edites el DuckDB original durante el descubrimiento.

## 6. `.env` local que debe crear Daniel

Crear en la raíz del taller un `.env` no versionado:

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

Añadir `.env` a `.gitignore`. Versionar solo `.env.example` con placeholders.

## 7. Verificación obligatoria

Ejecuta una verificación read-only que muestre:

1. Python usado y versión;
2. cada ruta absoluta resuelta;
3. existencia y tamaño de cada archivo;
4. shape y schema del Parquet principal;
5. claves principales del contrato JSON;
6. número de `trainable_feature_columns`;
7. estado de ambos quality gates;
8. rango temporal y número de tickers/CIK;
9. hash SHA-256 o metadata equivalente para lineage;
10. ruta exacta del archivo de 3.181 × 24, si todavía aparece, para clasificarlo correctamente.

No copies los datos al repositorio del taller. El adaptador será read-only y generará únicamente manifests, muestras pequeñas y outputs derivados ignorados por Git.

## 8. Condición de parada

Si la interfaz de 3.533 × 137 no se encuentra en la ruta exacta:

- no uses otro Parquet;
- no cambies el contrato;
- no empieces la Fase 1;
- informa de la ruta probada, el contenido de los directorios padre y el error exacto.

## 9. Prompt de reanudación para Codex

```text
Detén el avance a la Fase 1. Lee AGENTS.md actualizado y
CODEX_SEC_DATA_HANDOFF.md completos.

La detección anterior de un Parquet de 3.181 x 24 no corresponde a la interfaz
fundamental certificada. Repite exclusivamente el descubrimiento SEC usando las
rutas exactas y los scopes definidos en CODEX_SEC_DATA_HANDOFF.md. No busques ni
selecciones archivos por heurística y no uses DuckDB como fuente primaria.

Trabaja en modo read-only. Verifica los seis artefactos obligatorios, confirma el
shape 3.533 x 137 de fundamental_features_event_pit.parquet, lee la allowlist del
model_feature_contract.json y valida los estados ELIGIBLE_WITH_WARNINGS y
CERTIFIED. Identifica además la ruta exacta del archivo 3.181 x 24 para explicar
qué artefacto era.

Actualiza docs/DISCOVERY_INVENTORY.md y
 docs/DECISIONS/0001-project-scope.md, añade los comandos y evidencias de
verificación a la PR draft y vuelve a detenerte para mi aprobación. No crees
src/, configs/ ni feature/common-scaffold todavía.
```
