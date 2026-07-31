# Auditoría de Tiingo End-of-Day

- Fecha de ejecución live: 2026-07-31
- Rama: `feature/common-market-targets`
- Alcance: metadata y dos muestras de cinco sesiones; sin históricos completos
- Autenticación: `TIINGO_API_KEY` detectada en `.env`, nunca mostrada
- Persistencia de respuestas: ninguna
- Estado: `FULL_HISTORY_CERTIFIED`

## Fuente primaria y endpoints

Se utilizó exclusivamente la API oficial Tiingo End-of-Day:

```text
GET https://api.tiingo.com/tiingo/daily/{symbol}
GET https://api.tiingo.com/tiingo/daily/{symbol}/prices
    ?startDate=YYYY-MM-DD&endDate=YYYY-MM-DD
    &resampleFreq=daily&format=json
Authorization: Token ${TIINGO_API_KEY}
```

La clave se envió en el header y no apareció en URL, stdout, documentos ni
lineage. Referencias oficiales:

- [Tiingo End-of-Day API](https://www.tiingo.com/documentation/end-of-day)
- [Tiingo pricing and limits](https://www.tiingo.com/about/pricing)
- [Tiingo Terms of Use](https://api.tiingo.com/tos/)

La metadata expone `ticker`, `name`, `exchangeCode`, `startDate`, `endDate` y
`description`. La muestra de precios expuso exactamente:

```text
date, open, high, low, close, volume,
adjOpen, adjHigh, adjLow, adjClose, adjVolume,
divCash, splitFactor
```

OHLC y `divCash` se interpretan en la divisa de cotización por acción;
`volume`/`adjVolume`, en acciones; `splitFactor`, como factor adimensional.
La documentación oficial indica que los campos ajustados incorporan splits y
dividendos con metodología compatible con CRSP. El timestamp `00:00:00Z`
devuelto en `date` se conserva como etiqueta de sesión, no como cierre de
mercado. El cierre real procede del calendario XNYS.

## Resultado live por símbolo

Cada símbolo recibió HTTP 200 en metadata, en la muestra 2010-01-04 a
2010-01-08 y en la muestra 2025-12-15 a 2025-12-19. Cada muestra tuvo cinco
filas, cinco `adjClose` numéricos y cero campos nulos.

| Símbolo | Rol | CIK | Nombre Tiingo | Exchange | Metadata start | Metadata end al auditar | 2010 | 2025 | Campos |
|---|---|---|---|---|---:|---:|---:|---:|---|
| CVX | target Energy | 0000093410 | Chevron Corp | NYSE | 1970-01-02 | 2026-07-30 | 5/5 | 5/5 | 13/13 |
| DVN | target Energy | 0001090012 | Devon Energy Corp | NYSE | 1992-03-17 | 2026-07-30 | 5/5 | 5/5 | 13/13 |
| OXY | target Energy | 0000797468 | Occidental Petroleum Corp | NYSE | 1981-12-31 | 2026-07-30 | 5/5 | 5/5 | 13/13 |
| CTRA | target Energy | 0000858470 | Coterra Energy Inc | NYSE | 1990-02-08 | 2026-05-06 | 5/5 | 5/5 | 13/13 |
| OKE | target Energy | 0001039684 | Oneok Inc | NYSE | 1985-07-01 | 2026-07-30 | 5/5 | 5/5 | 13/13 |
| HAL | target Energy | 0000045012 | Halliburton Company | NYSE | 1972-06-01 | 2026-07-30 | 5/5 | 5/5 | 13/13 |
| CNP | target Utilities | 0001130310 | Centerpoint Energy Inc | NYSE | 1970-01-02 | 2026-07-30 | 5/5 | 5/5 | 13/13 |
| D | target Utilities | 0000715957 | Dominion Energy Inc | NYSE | 1984-10-03 | 2026-07-30 | 5/5 | 5/5 | 13/13 |
| PEG | target Utilities | 0000788784 | Public Service Enterprise Group Inc | NYSE | 1980-01-02 | 2026-07-30 | 5/5 | 5/5 | 13/13 |
| AEE | target Utilities | 0001002910 | Ameren Corp | NYSE | 1998-01-02 | 2026-07-30 | 5/5 | 5/5 | 13/13 |
| EIX | target Utilities | 0000827052 | Edison International | NYSE | 1980-01-02 | 2026-07-30 | 5/5 | 5/5 | 13/13 |
| AEP | target Utilities | 0000004904 | American Electric Power Company Inc | NASDAQ | 1970-01-02 | 2026-07-30 | 5/5 | 5/5 | 13/13 |
| XLE | benchmark | — | Energy Select Sector SPDR ETF | NYSE | 1998-12-22 | 2026-07-30 | 5/5 | 5/5 | 13/13 |
| XLU | benchmark | — | Utilities Select Sector SPDR ETF | NYSE | 1998-12-22 | 2026-07-30 | 5/5 | 5/5 | 13/13 |
| SPY | benchmark | — | SPDR S&P 500 ETF Trust | NYSE | 1993-01-29 | 2026-07-30 | 5/5 | 5/5 | 13/13 |

`5/5` significa cinco filas y cinco valores numéricos utilizables, no una
descarga de cobertura completa. Todos los `startDate` preceden 2010-01-01 y
todos los `endDate` superan 2026-01-23. La auditoría permite afirmar cobertura
de endpoints y de las ventanas muestreadas; los gaps de todo el historial se
medirán únicamente después de aceptar la ADR.

## Identidad y aliases

| Ticker canónico | CIK | Alias/intervalo | Resultado | Regla propuesta |
|---|---|---|---|---|
| CVX | 0000093410 | ninguno necesario | Tiingo cubre 2010 | descargar CVX |
| DVN | 0001090012 | ninguno necesario | Tiingo cubre 2010 | descargar DVN |
| OXY | 0000797468 | ninguno necesario | Tiingo cubre 2010 | descargar OXY |
| CTRA | 0000858470 | COG, hasta 2021-09-30, documental | Tiingo retropropaga CTRA; COG actual es otra entidad | descargar solo CTRA y conservar lineage COG |
| OKE | 0001039684 | ninguno necesario | Tiingo cubre 2010 | descargar OKE |
| HAL | 0000045012 | ninguno necesario | Tiingo cubre 2010 | descargar HAL |
| CNP | 0001130310 | ninguno necesario | Tiingo cubre 2010 | descargar CNP |
| D | 0000715957 | ninguno necesario | Tiingo cubre 2010 | descargar D |
| PEG | 0000788784 | ninguno necesario | Tiingo cubre 2010 | descargar PEG |
| AEE | 0001002910 | ninguno necesario | Tiingo cubre 2010 | descargar AEE |
| EIX | 0000827052 | ninguno necesario | Tiingo cubre 2010 | descargar EIX |
| AEP | 0000004904 | ninguno necesario | Tiingo cubre 2010 | descargar AEP |

La serie `CTRA` fue continua en las diez sesiones inspeccionadas entre
2021-09-27 y 2021-10-08. SEC EDGAR confirma que el mismo CIK tuvo el nombre
anterior Cabot Oil & Gas Corp hasta 2021-09-29. Consultar `COG` en Tiingo no
devuelve la serie histórica estadounidense y su nombre corresponde a otra
entidad. Por ello el alias no es una segunda fuente de precios y no debe
concatenarse. Referencia primaria: [SEC EDGAR, CIK 0000858470](https://www.sec.gov/edgar/browse/?CIK=0000858470).

## Límites, reproducibilidad y distribución

- La consulta se reproduce con símbolo, fechas, frecuencia, formato, endpoint
  oficial y una clave local.
- Tiingo publica límites por plan y advierte que pueden cambiar. La página
  consultada mostraba, para el plan inicial, límites aproximados de 50
  solicitudes/hora, 1.000/día, 1 GB/mes y 500 símbolos únicos/mes.
- La futura descarga debe aplicar timeout, retries acotados, backoff, hashes y
  manifest; nunca debe registrar el secreto.
- La metadata puede cambiar y los históricos pueden corregirse. Cada run debe
  conservar `download_timestamp`, parámetros saneados, hash y versión del
  registry.
- Los términos autorizan uso interno y no permiten asumir redistribución. Los
  históricos completos no se versionarán ni se incluirán en bundles.

## Validación histórica completa

La ejecución aprobada descargó 4.039 sesiones por símbolo, 60.585 filas en
total, entre 2010-01-04 y 2026-01-23. Los quince símbolos tienen cero gaps,
cero duplicados y cero precios no positivos respecto del calendario común.
XNYS y XNAS coincidieron exactamente en las 4.039 sesiones, aperturas y
cierres. Se observaron 34 cierres tempranos.

Una segunda ejecución inmediata recibió HTTP 429 por el límite horario. No se
reintentó fuera de la política: quality y manifest se regeneraron desde el
snapshot normalizado completo ya descargado. Este warning no altera los datos,
pero confirma que los integrantes deben respetar los límites de su plan.

## Conclusión

No se detectó un bloqueo de proveedor, cobertura o identidad. La cobertura
completa, los gaps, duplicados, acciones corporativas y calendario quedaron
certificados. La ADR 0004 está aceptada y el registry 1.0.0 congelado.
