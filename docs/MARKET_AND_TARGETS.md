# Mercado y targets certificados — Fase 5

- Estado: `CERTIFIED`
- Registry: `configs/data/market_universe.yaml` 1.0.0, frozen
- Fuente: Tiingo End-of-Day
- Periodo: 2010-01-01–2026-01-23
- Universo: 12 targets + XLE, XLU y SPY
- Run: `market-targets-2b5e5a5145ceed03`

## Calendario y timing

`exchange-calendars 4.13.2` devolvió 4.039 sesiones tanto para XNYS como para
XNAS, sin diferencias de fechas, aperturas o cierres. Se usa el calendario
común `US_EQUITY_XNYS_XNAS`. `decision_timestamp` es el cierre oficial más un
segundo, incluidos 34 cierres tempranos, y por tanto siempre es estrictamente
posterior al cierre de `t`.

## Outputs locales ignorados

| Output | Shape | SHA-256 |
|---|---:|---|
| `data/processed/market/native/market_prices_daily.parquet` | 60.585 × 23 | `51a3d9f8e54acd49a620678e697573aadc13cc065440e518f2a439c3eb30dccd` |
| `data/processed/market/native/market_corporate_actions.parquet` | 972 × 23 | `a3d3181be0d6126dc8cd8fc76e88b97ca9156554b32243378a9a170fcd6d577c` |
| `data/processed/market/native/decision_calendar_nyse.parquet` | 4.039 × 6 | `88ad950e3fb6d2f80acc0a45fa190da88ba2b26157314c7ec726c57a2085c6a3` |
| `data/processed/market/targets/market_targets_20d.parquet` | 48.468 × 12 | `611751ec6cfe26b4908dd127c6bd1d87445a2601a60b77b584640a06d4fd08cd` |
| `data/processed/market/market_quality.json` | JSON | `059d64dd44a241dcaea5a6d2ccb72159fecb0f3a02b9776bf74f667a2113d62b` |
| `data/processed/market/market_manifest.json` | JSON | `38c82eb5c3bd12dcbca36bc4bf9519eb4acedadd9b6fad3fd630ef065303f2c7` |

La muestra versionable contiene 24 × 12: un target válido y la última sesión
inválida por cada empresa. No contiene secretos ni rutas locales.

## Cobertura y quality

Cada símbolo contiene las mismas 4.039 sesiones entre 2010-01-04 y
2026-01-23: 2.264 train, 757 validation y 1.018 test. Los quince tienen cero
gaps, cero duplicados, cero precios no positivos y cero filas posteriores al
cutoff.

Solo las doce empresas tienen targets. Cada una aporta 3.979 válidos y 60
inválidos:

| Split | Filas por empresa | Válidos | Inválidos | Motivo |
|---|---:|---:|---:|---|
| train | 2.264 | 2.244 | 20 | cruce hacia validation |
| validation | 757 | 737 | 20 | cruce hacia test |
| test | 1.018 | 998 | 20 | horizonte final incompleto |

Total: 47.748 válidos y 720 inválidos. No se compactaron horizontes, no hubo
forward-fill ni interpolación.

## Fórmulas y acciones corporativas

Los veinte retornos son `log(adjClose[t+j]/adjClose[t+j-1])`; `divCash` no se
suma otra vez. RV20 usa `sqrt((252/20)*sum(r²))` sin centrar, y el retorno es
`adjClose[t+20]/adjClose[t]-1`.

Se auditaron 972 filas con acciones corporativas. Ejemplos reales:

- dividendo: AEE, 2010-03-08, `divCash=0.385`;
- split: CTRA, 2012-01-26, `splitFactor=2.0`.

CTRA contiene las diez sesiones esperadas entre 2021-09-27 y 2021-10-08. No
se descargó ni concatenó COG. AEP tiene cero diferencias frente al calendario
común.

## Reproducción

```bash
python -m synthfinance.cli build-market-targets
```

Requiere `TIINGO_API_KEY` local. La clave viaja en header, las respuestas raw
no se persisten y los históricos completos no se redistribuyen.
