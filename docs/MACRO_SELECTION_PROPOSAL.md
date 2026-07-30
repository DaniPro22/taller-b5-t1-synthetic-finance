# Propuesta final de selección macro

- Estado: **APPROVED — FROZEN IN REGISTRY 0.2.0**
- Fecha de auditoría: 2026-07-30
- Alcance: exactamente 15 variables nativas para aprobación humana
- Efecto operativo: ninguno; no modifica configuración ni descarga históricos

## 1. Metodología y fuentes

Las 31 candidatas se evaluaron por relevancia, cobertura desde 2009,
continuidad, semántica, disponibilidad, reproducibilidad, baja redundancia y
regla de agregación futura. FRED ya estaba validado. Para EIA se descubrió la
jerarquía API v2 antes de consultar cada hoja:

1. `/v2/`;
2. grupo: `petroleum`, `natural-gas` o `electricity`;
3. dataset;
4. hoja final;
5. metadata, facets y valores de facets;
6. muestra de diez filas y una fila ascendente para verificar cobertura.

Todas las consultas fueron efímeras, con `offset`, `length` y ordenación
explícitos. No se persistieron respuestas y `api_key` no aparece en URLs,
salidas, errores ni documentación.

Fuentes primarias:

- <https://www.eia.gov/opendata/documentation.php>
- <https://www.eia.gov/petroleum/supply/weekly/>
- <https://www.eia.gov/naturalgas/storage/>
- <https://www.eia.gov/naturalgas/monthly/>
- <https://www.eia.gov/electricity/monthly/>
- <https://fred.stlouisfed.org/docs/api/fred/>

## 2. Contrato común de consulta EIA v2

Las rutas de datos terminan en `/data/`. El contrato reproducible usa:

```text
frequency=<weekly|monthly|daily>
data[0]=<campo>
facets[<facet>][]=<valor>
sort[0][column]=period
sort[0][direction]=asc|desc
offset=<entero>
length=<entero, máximo JSON 5000>
api_key=<solo desde EIA_API_KEY>
```

La API devuelve `response.total` como texto. Aunque una serie tenga menos de
5.000 filas, el adapter deberá paginar hasta alcanzar `total` y deduplicar por
las claves de periodo y facets.

## 3. Endpoints, facets y definiciones comprobados

| ID | Ruta API v2 exacta | Frecuencia/campo | Facets exactos de consulta | Unidad | Definición oficial |
|---|---|---|---|---|---|
| E01 | `/v2/petroleum/stoc/wstk/data/` | weekly / `value` | `duoarea=NUS`, `product=EPC0`, `process=SAX`, `series=WCESTUS1` | `MBBL` | U.S. ending stocks of crude oil excluding SPR; la serie vigente y backcasted excluye lease stocks |
| E02 | `/v2/petroleum/sum/sndw/data/` | weekly / `value` | `duoarea=NUS`, `product=EPC0`, `process=FPF`, `series=WCRFPUS2` | `MBBL/D` | U.S. field production of crude oil |
| E03 | `/v2/petroleum/pnp/wiup/data/` | weekly / `value` | consulta: `series=WPULEUS3`; filas: `duoarea=NUS`, `product=(NA)`, `process=YUP` | `%` | U.S. percent utilization of refinery operable capacity |
| E04 | `/v2/petroleum/stoc/wstk/data/` | weekly / `value` | `duoarea=NUS`, `product=EPM0`, `process=SAE`, `series=WGTSTUS1` | `MBBL` | U.S. ending stocks of total gasoline |
| E05 | `/v2/natural-gas/stor/wkly/data/` | weekly / `value` | `duoarea=R48`, `product=EPG0`, `process=SWO`, `series=NW2_EPG0_SWO_R48_BCF` | `BCF` | Lower 48 working natural gas in underground storage |
| E06 | `/v2/natural-gas/prod/sum/data/` | monthly / `value` | `duoarea=NUS`, `product=EPG0`, `process=FPD`, `series=N9070US2` | `MMCF` | U.S. dry natural gas production; no es marketed production |
| U01 | `/v2/electricity/retail-sales/data/` | monthly / `sales` | `stateid=US`, `sectorid=ALL` | million kWh | sales to ultimate customers, all sectors, United States |
| U02 | `/v2/electricity/retail-sales/data/` | monthly / `price` | `stateid=US`, `sectorid=ALL` | cents/kWh | average price to ultimate customers: revenue divided by sales, no una tarifa regulada observada |
| U06 | `/v2/electricity/electric-power-operational-data/data/` | monthly / `generation` | `location=US`, `sectorid=99`, `fueltypeid=ALL` | thousand MWh | utility-scale net generation, all sectors and fuels, United States |
| U07 | `/v2/electricity/rto/daily-region-data/data/` | daily / `value` | `respondent=US48`, `type=D`, `timezone=Eastern` | MWh | daily demand for the Lower 48, aggregated in Eastern time |

En E03 el facet `product` devuelto es el valor especial `(NA)`. La consulta
más estable y reproducible filtra por el facet único de serie
`WPULEUS3`; los demás facets se validan en cada fila.

## 4. Resultados live mínimos

Cada prueba pidió las diez filas más recientes y una fila ascendente. Todos los
valores de las muestras fueron numéricos y no se observaron nulos.

| ID | HTTP metadata/muestra | Filas | Num./nulos | Muestra | Cobertura API | Total | Paginar | Estado |
|---|---|---:|---:|---|---|---:|---|---|
| E01 | 200/200 | 10 | 10/0 | 2026-05-22–2026-07-24 | 1982-08-20–2026-07-24 | 2.287 | sí | validada |
| E02 | 200/200 | 10 | 10/0 | 2026-05-22–2026-07-24 | 1983-01-07–2026-07-24 | 2.270 | sí | validada |
| E03 | 200/200 | 10 | 10/0 | 2026-05-22–2026-07-24 | 1990-11-02–2026-07-24 | 1.865 | sí | suplente validada |
| E04 | 200/200 | 10 | 10/0 | 2026-05-22–2026-07-24 | 1990-01-05–2026-07-24 | 1.908 | sí | suplente validada |
| E05 | 200/200 | 10 | 10/0 | 2026-05-15–2026-07-17 | 2010-01-01–2026-07-17 | 864 | sí | validada con hueco inicial |
| E06 | 200/200 | 10 | 10/0 | 2025-07–2026-04 | 1997-01–2026-04 | 352 | sí | validada |
| U01 | 200/200 | 10 | 10/0 | 2025-08–2026-05 | 2001-01–2026-05 | 305 | sí | validada |
| U02 | 200/200 | 10 | 10/0 | 2025-08–2026-05 | 2001-01–2026-05 | 305 | sí | validada |
| U06 | 200/200 | 10 | 10/0 | 2025-08–2026-05 | 2001-01–2026-05 | 305 | sí | validada |
| U07 | 200/200 | 10 | 10/0 | 2026-07-20–2026-07-29 | 2019-01-01–2026-07-29 | 2.767 | sí | excluida del principal |

Campos observados:

- petroleum/natural gas: `period`, `duoarea`, `area-name`, `product`,
  `product-name`, `process`, `process-name`, `series`,
  `series-description`, `units`, `value`;
- retail sales: `period`, `stateid`, `stateDescription`, `sectorid`,
  `sectorName`, campo solicitado y `<campo>-units`;
- generation: los anteriores más `fueltypeid`, `fuelTypeDescription`;
- EIA-930: `period`, `respondent`, `respondent-name`, `type`, `type-name`,
  `timezone`, `timezone-description`, `value`, `value-units`.

No hubo errores HTTP. La advertencia común informa del límite JSON de 5.000
filas y recomienda restricciones o paginación.

## 5. Resolución de E01

La definición anterior era incorrecta. El identificador
`W_EPC0_SAX_NUS_MBBL` corresponde a la versión que incluía lease stocks y
termina el 2016-09-30. Desde octubre de 2016 EIA excluye lease stocks de los
inventarios comerciales y publicó una historia backcasted comparable.

E01 queda propuesta como:

> **U.S. Commercial Crude Oil Ending Stocks, Excluding SPR and Lease Stocks**

Su facet vigente es `series=WCESTUS1`, dentro de
`/v2/petroleum/stoc/wstk/data/`, con `process=SAX`. El mismo texto
`WCESTUS1` sigue rechazado como código FRED; en EIA no es una ruta, sino un
valor válido del facet `series`.

## 6. Resolución de E02

`WCRFPUS2` no es una ruta API v2. Es el valor exacto del facet `series`
dentro de `/v2/petroleum/sum/sndw/data/`. La jerarquía, `process=FPF` y la
unidad `MBBL/D` demuestran su correspondencia con U.S. field production of
crude oil. Puede conservarse como identificador de serie y lineage, nunca como
endpoint independiente.

## 7. Comparación Utilities

| Variable | Información | Frecuencia/unidad | Solape | Cobertura | Decisión propuesta |
|---|---|---|---|---|---|
| U02 | ingreso medio minorista por kWh | mensual, cents/kWh | parcial con U04 | 2001– | mantener: canal de precio final |
| U04 | PPI de la industria Utilities | mensual, índice NSA | precio sectorial, redundante con U02 | 2003– | mover a suplente |
| U06 | generación física utility-scale | mensual, thousand MWh | algo relacionada con U01/U03, pero mide oferta física | 2001– | incorporar |

U06 aporta una magnitud física y una restricción futura de suma mensual. U04
aporta otro índice de precios, por lo que es menos informativa una vez incluido
U02. U01, U03 y U06 no son equivalentes: miden ventas finales, índice de
actividad y generación física, respectivamente.

U07 empieza el 2019-01-01 y no cubre train 2009–2018; queda fuera del conjunto
principal pese a estar técnicamente validada.

## 8. Propuesta revisada 5/5/5

| # | ID | Variable | Grupo | Fuente/código | Frecuencia | Unidad/tipo | Cobertura | Agregación futura | Disponibilidad | Riesgo | Suplente |
|---:|---|---|---|---|---|---|---|---|---|---|---|
| 1 | G01 | Initial Claims | global | FRED `ICSA` | semanal | number/count | 1967– | conservar total semanal | release ETA | revisiones | G08 |
| 2 | G02 | Core CPI | global | FRED `CPILFESL` | mensual | index/index | 1957– | referencia mensual | release CPI | revisión estacional | G11 |
| 3 | G03 | Industrial Production | global | FRED `INDPRO` | mensual | index/index | 1919– | referencia/promedio | G.17 | revisiones | G04 |
| 4 | G05 | Nonfarm Payrolls | global | FRED `PAYEMS` | mensual | thousand persons/count | 1939– | referencia mensual | Employment Situation | benchmark revisions | G08 |
| 5 | G06 | Real GDP | global | FRED `GDPC1` | trimestral | chained USD/flow average | 1947– | promedio trimestral | GDP release | revisiones | G09 |
| 6 | E01 | Commercial Crude Stocks ex SPR and lease | Energy | EIA `WCESTUS1` facet | semanal | MBBL/stock | 1982– | endpoint semanal | WPSR | historia backcasted | E04 |
| 7 | E02 | Crude Field Production | Energy | EIA `WCRFPUS2` facet | semanal | MBBL/D/flow average | 1983– | promedio semanal | WPSR | estimación revisable | E03 |
| 8 | E05 | Lower 48 Working Gas Storage | Energy | EIA `NW2_EPG0_SWO_R48_BCF` | semanal | BCF/stock | 2010– | endpoint semanal | WNGSR | ocho meses iniciales ausentes | E04 |
| 9 | E06 | Dry Natural Gas Production | Energy | EIA `N9070US2` | mensual | MMCF/flow sum | 1997– | suma mensual | Natural Gas Monthly | revisiones | E02 |
| 10 | E08 | Final Demand Energy PPI | Energy | FRED `PPIDES` | mensual | index/index | 2009-11– | referencia mensual | PPI release | seis meses iniciales ausentes | E03 |
| 11 | U01 | Retail Electricity Sales | Utilities | EIA retail `sales`, US/ALL | mensual | million kWh/flow sum | 2001– | suma mensual | Electric Power Monthly | meses de facturación | U06 |
| 12 | U02 | Average Retail Electricity Price | Utilities | EIA retail `price`, US/ALL | mensual | cents/kWh/price | 2001– | promedio mensual | Electric Power Monthly | no es tarifa regulada | U04 |
| 13 | U03 | Industrial Production: Utilities | Utilities | FRED `IPUTIL` | mensual | index/index | 1939– | referencia mensual | G.17 | mezcla gas/electricidad | U04 |
| 14 | U05 | Utilities Value Added as % GDP | Utilities | FRED `VAPGDPU` | trimestral | percent/ratio | 2005– | referencia y bounds | GDP by Industry | revisiones BEA | U04 |
| 15 | U06 | Utility-Scale Net Generation | Utilities | EIA generation, US/99/ALL | mensual | thousand MWh/flow sum | 2001– | suma mensual | Electric Power Monthly | revisiones/facets | U04 |

**Selección aprobada y congelada en `configs/data/macro_mvp.yaml`.**

## 9. Suplentes validados

| Grupo | Candidata | Validación | Uso |
|---|---|---|---|
| global | G04 `TCU` | FRED 200, metadata y muestra válidas | sustituir G03 si se prioriza capacidad |
| global | G08 `UNRATE` | FRED 200, metadata y muestra válidas | sustituir G05 |
| Energy | E03 `WPULEUS3` | EIA v2 200; 1990–; %, semanal | sustituir E08/E02 |
| Energy | E04 `WGTSTUS1` | EIA v2 200; 1990–; MBBL, semanal | sustituir E01/E05 |
| Utilities | U04 `PCU221221` | FRED 200; 2003–; índice mensual | recuperar canal de precio productor |
| Utilities | U07 EIA-930 | EIA v2 200; 2019–; MWh diarios | solo experimentos con cobertura corta |

## 10. Riesgos aceptados y controles

- E05 empieza el 2010-01-01 y E08 el 2009-11-01: no se propone mover el inicio
  común; deben conservarse como ausentes durante sus tramos iniciales o
  sustituirse explícitamente.
- Latest-vintage puede contener revisiones posteriores; no es PIT estricto.
- EIA no proporciona un release timestamp histórico por fila para estos
  datasets. Se requiere calendario/lag aprobado y precisión explícita.
- E01 usa la historia backcasted que excluye lease stocks; esta discontinuidad
  metodológica debe quedar en lineage.
- U02 es average revenue per kWh, no una tarifa observada.
- U06 es utility-scale y no incluye toda la generación behind-the-meter.
- La lista y los lags fueron aprobados y están congelados en el registry
  `0.2.0`.

La aprobación humana del 2026-07-30 aceptó:

1. ADR 0003 y `release_aware_latest_vintage`;
2. distribución 5/5/5;
3. sustitución de U04 por U06;
4. tratamiento de los huecos iniciales de E05 y E08;
5. las quince definiciones y suplentes anteriores.

## 11. Resultado de implementación y siguiente acción

La descarga histórica completa terminó con 15/15 series, grupos separados,
frecuencia nativa, cero interpolación y cero filas diarias. El quality report
local devuelve `CERTIFIED`. La siguiente acción es abrir la PR de la Fase 3
contra `develop`; no corresponde iniciar la Fase 4.
