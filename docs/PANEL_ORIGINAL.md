# Panel original de referencia — Fase 6

## Resultado

La Fase 6 construye un panel wide de estado conocido en cada decisión de mercado:

```text
data/processed/panel/original/panel_original_asof.parquet
shape = 48.468 × 395
primary key = (decision_date, ticker)
```

Las 48.468 filas son exactamente 4.039 sesiones × 12 empresas. El panel está
indexado por sesiones, pero no convierte macro ni fundamentales en observaciones
diarias: mantiene el último estado legalmente disponible, su antigüedad, máscaras
y pulsos de publicación.

## Fuentes certificadas

| Fuente | Shape | SHA-256 |
|---|---:|---|
| Macro global | 1.476 × 28 | `a75a7adb75b297e39058ce3ae34dc76b3503d9a0e178aed711006c85b7733e76` |
| Macro Energy | 2.896 × 28 | `8e5836d73d4466cc49fd67e6de27019064b3e91448e7d0ab277f03aa5a572b18` |
| Macro Utilities | 825 × 28 | `be8d9241c9fbbc55ea41f93032ef8e344feb65bacc5c27f858f618427c9c7c26` |
| Fundamentales Energy | 3.456 × 30 | `679bf4e5a1ef037bb946bb87dc369c5e848c2b4860e17c71c025cd59d329f343` |
| Fundamentales Utilities | 3.531 × 30 | `53a24cbb7295ee908038e007faa940a7c68f3494e7fdca23ca10669288a7e982` |
| Mercado | 60.585 × 23 | `51a3d9f8e54acd49a620678e697573aadc13cc065440e518f2a439c3eb30dccd` |
| Calendario | 4.039 × 6 | `88ad950e3fb6d2f80acc0a45fa190da88ba2b26157314c7ec726c57a2085c6a3` |
| Targets | 48.468 × 12 | `611751ec6cfe26b4908dd127c6bd1d87445a2601a60b77b584640a06d4fd08cd` |

El pipeline verifica cada hash contra el manifest de su fase antes de leer y
vuelve a verificar las fuentes después de construir el panel.

## Semántica as-of

### Macro

Para cada serie se selecciona la última fila cuyo `available_at_ts` cumple:

```text
available_at_ts <= decision_timestamp
```

Cada empresa recibe las cinco macro globales y solo las cinco de su sector. Las
cinco del sector contrario tienen `applicable_mask=0`, `observed_mask=0` y valor
nulo; no son missing imputable. Una variable aplicable usa `applicable_mask=1` y
`observed_mask=1` solo cuando existe un valor conocido as-of.

### Fundamentales

Para cada `(ticker, cik, feature_id)` y decisión:

1. se filtran versiones disponibles as-of;
2. se selecciona el `period_end` más reciente;
3. dentro de ese periodo se desempata por `available_at_ts`, `version_number` y
   `accession_number`.

Un amendment o restatement tardío de un periodo antiguo genera el evento
auditable, pero no sustituye un periodo fiscal posterior ya disponible.

### Flags y staleness

- `release_flag` y `filing_flag` son pulsos: valen uno únicamente en la primera
  decisión que consume una nueva publicación y vuelven a cero después.
- `staleness_calendar_days` es el número entero de días completos transcurridos
  entre `available_at_ts` y `decision_timestamp`.
- La staleness macro observada está entre 0 y 91 días.
- La staleness fundamental puede ser larga si la fuente deja de publicar una
  feature: el máximo es 3.252 días para capex de CTRA. Se conserva como warning,
  no se imputa ni se descarta silenciosamente.

## Roles de columnas

| Rol | Columnas | Entrenables en el panel original |
|---|---:|---|
| `feature` | 235 | Sí, sujeto a la Fase 7 |
| `identifier` | 6 | No |
| `label` | 8 | No; uso exclusivo como target y lineage del target |
| `lineage` | 98 | No |
| `trace_only` | 48 | No |

Los niveles OHLCV raw/adjusted de la empresa y XLE/XLU/SPY se conservan solo
para trazabilidad. No se transforman ni se habilitan como inputs entrenables.
Los dos targets y sus campos auxiliares son exclusivamente labels.

## Targets y splits

| Split | Filas | Targets válidos | Targets inválidos |
|---|---:|---:|---:|
| train | 27.168 | 26.928 | 240 |
| validation | 9.084 | 8.844 | 240 |
| test | 12.216 | 11.976 | 240 |

Las 720 filas inválidas se conservan con `target_is_valid=false`: 480 cruzan
una frontera de split y 240 pertenecen al horizonte final incompleto. El
downstream podrá excluirlas sin cambiar la rejilla del panel.

## Outputs y hashes

| Output | Estado | SHA-256 |
|---|---|---|
| `panel_original_asof.parquet` | local ignorado | `6368e79311c9e665251728cf5db5651c7a5540f20c48db6760fd8d4460a83a44` |
| `panel_original_quality.json` | local ignorado | generado en cada build |
| `panel_original_manifest.json` | local ignorado | generado en cada build |
| `panel_original_column_dictionary.json` | local ignorado | `c703f0670b61846f99d718704886335c5188c6da15fc0944d315ace2641891dc` |
| `data/sample/panel_original_sample.csv` | muestra versionable, 24 filas | generado en cada build |

El manifest registra hashes de configuración, inputs y outputs. Las rutas son
relativas y no contienen secretos ni rutas personales.

## Quality gates

- 48.468 filas, 12 tickers, 4.039 sesiones por ticker;
- cero duplicados `(decision_date, ticker)`;
- cero `available_at_ts > decision_timestamp`;
- cero staleness negativa;
- cero contaminación sectorial;
- 720 targets inválidos preservados;
- precios `trace_only` y targets `label`;
- fuentes sin cambios y outputs ignorados;
- cero imputación, interpolación, transformaciones, ventanas o generación.

## Reproducción

```bash
python -m synthfinance.cli build-original-panel
```

Requiere que los productos certificados de las Fases 3–5 existan en las rutas
relativas congeladas. CI usa fixtures pequeños y no necesita datos completos.
