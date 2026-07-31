# Propuesta de mercado y targets — Fase 5

- Estado: **PROPOSAL — NOT FROZEN**
- ADR asociada: `docs/DECISIONS/0004-market-source-and-targets.md` (`Proposed`)
- Periodo propuesto: 2010-01-01 a 2026-01-23
- Proveedor: Tiingo End-of-Day
- Calendario de decisión: cierre oficial XNYS de cada sesión

## Registry propuesto

| # | Símbolo | CIK | Grupo | Rol | Target | Fuente | Símbolo de descarga | Cobertura metadata | Alias |
|---:|---|---|---|---|---|---|---|---|---|
| 1 | CVX | 0000093410 | Energy | empresa | sí | Tiingo EOD | CVX | 1970-01-02–2026-07-30 | ninguno |
| 2 | DVN | 0001090012 | Energy | empresa | sí | Tiingo EOD | DVN | 1992-03-17–2026-07-30 | ninguno |
| 3 | OXY | 0000797468 | Energy | empresa | sí | Tiingo EOD | OXY | 1981-12-31–2026-07-30 | ninguno |
| 4 | CTRA | 0000858470 | Energy | empresa | sí | Tiingo EOD | CTRA | 1990-02-08–2026-05-06 | COG documental hasta 2021-09-30 |
| 5 | OKE | 0001039684 | Energy | empresa | sí | Tiingo EOD | OKE | 1985-07-01–2026-07-30 | ninguno |
| 6 | HAL | 0000045012 | Energy | empresa | sí | Tiingo EOD | HAL | 1972-06-01–2026-07-30 | ninguno |
| 7 | CNP | 0001130310 | Utilities | empresa | sí | Tiingo EOD | CNP | 1970-01-02–2026-07-30 | ninguno |
| 8 | D | 0000715957 | Utilities | empresa | sí | Tiingo EOD | D | 1984-10-03–2026-07-30 | ninguno |
| 9 | PEG | 0000788784 | Utilities | empresa | sí | Tiingo EOD | PEG | 1980-01-02–2026-07-30 | ninguno |
| 10 | AEE | 0001002910 | Utilities | empresa | sí | Tiingo EOD | AEE | 1998-01-02–2026-07-30 | ninguno |
| 11 | EIX | 0000827052 | Utilities | empresa | sí | Tiingo EOD | EIX | 1980-01-02–2026-07-30 | ninguno |
| 12 | AEP | 0000004904 | Utilities | empresa | sí | Tiingo EOD | AEP | 1970-01-02–2026-07-30 | ninguno |
| 13 | XLE | — | benchmark Energy | ETF | no | Tiingo EOD | XLE | 1998-12-22–2026-07-30 | ninguno |
| 14 | XLU | — | benchmark Utilities | ETF | no | Tiingo EOD | XLU | 1998-12-22–2026-07-30 | ninguno |
| 15 | SPY | — | benchmark mercado | ETF | no | Tiingo EOD | SPY | 1993-01-29–2026-07-30 | ninguno |

Los metadatos se observaron el 2026-07-31 y no constituyen un snapshot
congelado. Todos los símbolos pasaron muestras al inicio común y cerca del
cutoff. El registry definitivo solo se creará después de aprobación humana.

## Contrato de precios propuesto

El futuro dataset conservará una fila por símbolo y sesión, sin crear filas
para ausencias del proveedor:

```text
symbol, canonical_ticker, cik, sector, role,
session_date, market_open_ts, market_close_ts, decision_timestamp,
open, high, low, close, volume,
adj_open, adj_high, adj_low, adj_close, adj_volume,
div_cash, split_factor, currency,
source, source_symbol, download_timestamp,
request_lineage_json, raw_record_hash, quality_flag
```

Reglas:

- `session_date` se reconcilia contra el calendario XNYS.
- `market_close_ts == decision_timestamp`, incluidos cierres tempranos.
- `download_timestamp` describe la ingesta y no disponibilidad intradía.
- no hay forward-fill ni interpolación;
- los campos raw se conservan junto a los ajustados;
- `adj_close` se usa como total-return price para labels;
- el nivel de `adj_close` no será una feature downstream sin transformación;
- el manifest registrará hashes y parámetros saneados, nunca la clave.

## Targets exactos

Para cada empresa y sesión `t`, con precios total return positivos en las 21
sesiones `t..t+20`:

```text
r[t+j] = log(P[t+j] / P[t+j-1]), j=1..20
RV20[t] = sqrt((252 / 20) * sum(r[t+j]^2, j=1..20))
future_total_return_20d[t] = P[t+20] / P[t] - 1
```

El label utiliza exclusivamente `t+1..t+20`. `P[t]` es el ancla conocida al
cierre de la decisión; ningún precio futuro entra en features. Se conservarán
`horizon_start`, `horizon_end` y `max_target_market_timestamp` para demostrar
qué futuro se usó solo como etiqueta.

Las funciones puras están en `src/synthfinance/data/market_targets.py` y no
descargan ni escriben datos. Los tests verifican una trayectoria con retorno
logarítmico constante: `RV20 = sqrt(252) * 0.01` y retorno futuro
`exp(0.2) - 1`.

## Política de fronteras, gaps y calendario

Orden de validación por fecha de decisión:

1. Si no quedan 20 sesiones oficiales: `incomplete_future_horizon`.
2. Si la decisión está fuera de train/validation/test:
   `decision_outside_target_split`.
3. Si las 21 sesiones `t..t+20` no comparten split:
   `crosses_split_boundary`.
4. Si falta cualquier precio: `missing_price_in_horizon`.
5. Si un precio es nulo, no finito o no positivo:
   `invalid_total_return_price`.
6. Solo entonces se calculan ambos targets y `target_is_valid=true`.

No se compacta el horizonte a las siguientes 20 filas disponibles del activo:
la autoridad es el calendario oficial. De este modo una sesión ausente no se
oculta. Los cierres tempranos usan su hora oficial; por ejemplo, el
2024-07-03 cierra a las 17:00 UTC.

## Aliases e identidad

No se requiere alias operativo para reconstruir 2010–2026. Para `CTRA`, Tiingo
ya ofrece datos bajo el ticker actual desde 1990 y una muestra alrededor del
2021-10-01 es continua. SEC mantiene el mismo CIK para Cabot Oil & Gas y
Coterra. El código `COG` actual de Tiingo apunta a otra entidad y no debe
consultarse ni concatenarse. Se propone guardar:

```text
canonical_ticker: CTRA
source_symbol: CTRA
cik: 0000858470
documentary_alias: COG
alias_valid_to: 2021-09-30
download_enabled_for_alias: false
```

Cada precio se enlazará por ticker canónico, símbolo fuente, CIK e intervalo;
nunca por similitud textual.

## Riesgos y gates para la segunda subfase

- La cobertura completa y los gaps aún no se han medido.
- Tiingo puede corregir históricos; hacen falta hashes y manifest por run.
- El ajuste total return debe comprobarse con eventos de dividendo/split en el
  histórico completo antes de certificarlo.
- Debe comprobarse el límite del plan de cada integrante.
- AEP cotiza en NASDAQ, aunque el experimento use XNYS como calendario común.
- CTRA tiene un cambio de nombre/ticker y una operación corporativa posterior
  al cutoff; la selección termina antes de esa operación.
- No se redistribuirán históricos sin permiso escrito.

## Decisión humana pendiente

Aprobar o corregir conjuntamente la ADR 0004, el registry de 15 símbolos, el
alias documental CTRA/COG y las fórmulas/políticas anteriores. Solo después se
podrá crear la configuración congelada e implementar la descarga completa.
