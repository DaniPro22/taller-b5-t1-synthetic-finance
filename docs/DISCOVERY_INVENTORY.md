# Inventario de descubrimiento

Fecha de inspección: 2026-07-29

Fase: 0 — Descubrimiento

Estado: completo para revisión; no autoriza la Fase 1

## 1. Alcance de la inspección

La inspección fue deliberadamente de solo lectura sobre:

- los materiales del módulo `Modulo_5_IA_Generativa`;
- las variables de entorno de rutas definidas en `AGENTS.md`;
- los candidatos de datos SEC bajo `Master_MIAX_14`;
- el proyecto local `TFM` que produjo los datos fundamentales;
- los metadatos Parquet y las vistas del DuckDB candidato.

No se copiaron datos, notebooks ni materiales docentes al repositorio. No se
descargaron datos y no se implementó código del pipeline.

## 2. Materiales docentes locales

Los siguientes archivos permanecen fuera del repositorio:

| Archivo | Bytes | SHA-256 |
|---|---:|---|
| `2026_Taller_Generativos.pdf` | 1.123.979 | `969AA4F7845148FDF8943FAADA163DA6229B28070D7EF96986284F53EF8478A7` |
| `Taller_B5_T1.pdf` | 53.910 | `69B2CB44DB19DCCF5D2895017E3734E014359EFB6D37BB6D6AB6901CD5B30977` |
| `Taller_con_Datos_SP500_promedio.ipynb` | 2.149.282 | `CDE64641F62649FB8821FA6E0A578B3609B1F94E623DC3BE2390C8AF7A1A4EE4` |
| `Taller_GANs.ipynb` | 1.233.034 | `78E6B09BA427C35C8DC6766AB07FA5051F2F0047EF4446582D139EA631D0A0C5` |
| `Taller_Gaussian_solution.ipynb` | 925.703 | `AA20228AD94B45523494479397B9671ABF1FECFDE727CCD2D6DD4B97701F3D60` |

`AGENTS.md` sí se copió como contrato vinculante. Su hash, tanto en la
ubicación original como en el repositorio, es:

```text
689244F76037E57F69DCA0DA0B8487CAFCB9C12445FBDEE3D385B185C84B545F
```

### Decisión pendiente

No subir materiales del profesor a GitHub salvo autorización expresa y
confirmación de licencia. Los notebooks nuevos exigidos por el proyecto serán
artefactos propios y reproducibles.

## 3. Entorno técnico detectado

| Componente | Estado |
|---|---|
| Sistema operativo | Windows |
| Git | 2.53.0.windows.1 |
| GitHub CLI | 2.95.0 |
| Sesión GitHub | autenticada como `DaniPro22` |
| Python activo | 3.14.3 |
| Python requerido | 3.11, instalado en `C:/Users/dgall/AppData/Local/Programs/Python/Python311/python.exe` |
| `uv` | disponible |
| `ruff` global | no detectado |
| `pytest` global | no detectado |
| Protección en repositorio privado | no disponible con el plan actual (HTTP 403) |

El Python activo no cumple el contrato. La Fase 1 deberá crear el entorno con
Python 3.11 de forma explícita y nunca depender del `python` global.

## 4. Rutas configuradas

En el momento de la inspección estaban vacías:

```text
PROJECT_DATA_ROOT
SEC_PROCESSED_ROOT
SEC_DUCKDB_PATH
ARTIFACT_ROOT
```

No se inspeccionaron ni registraron los valores de `FRED_API_KEY`,
`EIA_API_KEY` u otros secretos.

## 5. Fuente SEC candidata

Se localizó una fuente externa reutilizable:

```text
C:/Users/dgall/Desktop/Master_MIAX_14/TFM/data
```

Resumen:

| Métrica | Valor |
|---|---:|
| Archivos | 17.450 |
| Tamaño total | 4.057.309.966 bytes |
| Repositorio productor | Git inicializado, sin commits y sin remote |

La falta de commits del productor impide asociar los datos a una versión de
código. El adaptador deberá compensarlo mediante hashes de entrada y manifests,
pero se recomienda versionar separadamente el productor antes de regenerar
datos.

### 5.1 Parquet principal encontrado

```text
C:/Users/dgall/Desktop/Master_MIAX_14/TFM/data/processed/features/
features_fundamental_by_filing.parquet
```

Perfil observado:

| Propiedad | Valor |
|---|---:|
| Tamaño | 345.644 bytes |
| Filas | 3.181 |
| Columnas | 24 |
| Tickers | 52 |
| `available_at` mínimo | 2009-05-07 |
| `available_at` máximo | 2026-05-11 |
| Nulos en `ticker`, `cik`, `available_at`, `filed`, `period_end`, `form` | 0 |

Columnas:

```text
ticker, cik, entity_name, accn, form, fy, fp, filed, available_at,
assets_usd, equity_usd, liabilities_usd, long_term_debt_usd,
net_income_usd, operating_cash_flow_ytd_usd, revenue_usd, period_end,
n_features_present, debt_to_assets, liabilities_to_assets,
equity_to_assets, return_on_assets_reported, profit_margin_reported,
operating_cash_flow_to_net_income
```

También existe:

```text
features_fundamental_selected_observations.parquet
```

con 18.192 filas, 25 columnas, 52 tickers y cobertura de disponibilidad
2009-05-07 a 2026-05-11.

### 5.2 Discrepancia con el contrato

`AGENTS.md` describe un `fundamental_features_event_pit.parquet` con 3.533
eventos, 137 columnas y 95 potenciales features. Esa tabla no se encontró. El
Parquet disponible tiene 3.181 filas y 24 columnas.

Tampoco se encontraron con los nombres exigidos:

- `fundamental_features_event_pit.parquet`;
- `fundamentals_quarterly_pit.parquet`;
- `fundamentals_ttm_pit.parquet`;
- `fundamental_ratios_pit.parquet`;
- `fundamental_restatements.parquet`.

Se encontraron tres variantes de
`features_fundamental_by_filing.parquet`: completa, `manual_downloads` y una
muestra `sp500_sector_sample_2_per_sector`. Ninguna debe elegirse
silenciosamente.

### 5.3 DuckDB candidato

Existe:

```text
C:/Users/dgall/Desktop/Master_MIAX_14/TFM/data/processed/
sec_fundamentals.duckdb
```

Contiene 15 vistas, pero todas apuntan a rutas absolutas antiguas bajo:

```text
C:/Users/dgall/OneDrive/Desktop/Master_MIAX_14/TFM/...
```

Las consultas fallan porque esos archivos ya no están en esa ubicación. La base
DuckDB no es una entrada operativa hasta regenerar sus vistas o construir el
adaptador directamente sobre Parquet. No se modificó el DuckDB.

## 6. Fuentes no encontradas

No se encontraron todavía:

- un registry de las 18 variables macro;
- datos ALFRED/FRED con vintages;
- datos EIA con metadata de publicación;
- calendario/release manifest de las series macro;
- precios de XLE, XLU, SPY y anchors con contrato PIT;
- membresía histórica PIT para un portfolio de acciones;
- temperatura, HDD/CDD o EIA-930;
- variables de entorno del nuevo proyecto.

Esto es esperable en Fase 0, pero bloquea las fases de datos si no se resuelve.

## 7. Árbol objetivo propuesto

Se adopta como objetivo el árbol normativo de la sección 6 de `AGENTS.md`.
La construcción será incremental; no se crearán archivos vacíos sin contrato.

```text
taller-b5-t1-synthetic-finance/
├── AGENTS.md
├── README.md
├── LICENSE
├── pyproject.toml
├── requirements-lock.txt
├── .env.example
├── .gitignore
├── .pre-commit-config.yaml
├── .github/
├── configs/
│   ├── data/
│   ├── splits/
│   ├── benchmark/
│   ├── models/
│   ├── downstream/
│   └── mixtures/
├── data/
│   ├── manifests/
│   └── sample/
├── docs/
│   ├── DECISIONS/
│   ├── ARCHITECTURE.md
│   ├── DATA_CONTRACTS.md
│   ├── PIT_AND_LEAKAGE.md
│   ├── EXPERIMENT_PROTOCOL.md
│   ├── CONTRIBUTING.md
│   └── HANDOFF_MODELS.md
├── notebooks/
├── scripts/
├── src/synthfinance/
│   ├── data/
│   ├── constraints/
│   ├── models/
│   ├── generation/
│   ├── downstream/
│   ├── metrics/
│   └── reporting/
├── tests/
└── artifacts/
```

La lista exacta de archivos de `AGENTS.md` prevalece sobre este resumen.

## 8. Riesgos priorizados

| Prioridad | Riesgo | Impacto | Tratamiento requerido |
|---|---|---|---|
| Crítica | Tabla SEC esperada no existe con el contrato descrito | Fase 4 y piloto fundamental | ADR específica y decisión de fuente |
| Crítica | DuckDB contiene rutas absolutas obsoletas | Adaptador DuckDB no operativo | Regenerar vistas o usar Parquet read-only |
| Alta | No hay fuentes macro/vintages inventariadas | Fases 3 y 5 | Probar serie por serie, sin proxies silenciosos |
| Alta | No hay precios/membresía PIT | Target y downstream | Decidir XLE/XLU o conseguir membresía histórica |
| Alta | Productor SEC sin commits | Lineage insuficiente | Hashes/manifests y versionado del productor |
| Alta | Python activo 3.14, contrato 3.11 | Reproducibilidad | Bootstrap explícito de Python 3.11 |
| Media | Scope grande para el taller | Riesgo de no terminar | Cerrar MVP antes de ampliar variables |
| Media | Material docente sin licencia confirmada | Riesgo de redistribución | Mantenerlo fuera del repositorio |
| Alta | GitHub rechazó la protección de ramas privadas con HTTP 403 | `main` y `develop` aún no están protegidas | GitHub Pro o repositorio público tras auditoría de licencia/secretos |
| Media | Coste de 4 generadores × mixtures × 5 seeds | Tiempo de cómputo | Smoke CPU y presupuesto antes de runs completos |

## 9. Resultado de Fase 0

Completado:

- inventario del workspace;
- localización de la fuente SEC candidata;
- inspección de schemas y cobertura básica;
- diagnóstico del DuckDB;
- riesgos y árbol objetivo;
- ADR 0001 propuesta.
- repositorio remoto privado y ramas `main`, `develop` y
  `feature/common-discovery`;
- issue y PR draft de Fase 0.

No realizado, por diseño:

- scaffold Python;
- configuración ejecutable;
- ingesta o descarga;
- adaptación SEC;
- baseline;
- downstream;
- modelos avanzados;
- tests del pipeline.

La Fase 1 requiere aprobación expresa de la ADR 0001.
