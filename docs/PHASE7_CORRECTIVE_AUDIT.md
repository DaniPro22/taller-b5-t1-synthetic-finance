# Auditoría correctiva de Fase 7

- Fecha: 2026-08-08
- Rama: `feature/common-benchmark`
- Alcance: scaler CTRA–OCF, cardinalidad del benchmark y round-trip reversible
- Fase 8: no iniciada

## 1. CTRA × `quarterly_operating_cash_flow_usd`

La interfaz diaria contiene 2.183 filas observadas de train para CTRA, pero esas
filas representan estados as-of repetidos entre publicaciones. La evidencia de
filings es:

- 17 valores distintos;
- 17 `available_at_ts` distintos;
- 17 periodos fiscales distintos;
- 17 pulsos `filing_flag`;
- rango de decisión observado: 2010-04-30 a 2018-12-31.

El valor USD 129.488.000 permanece durante 1.197 sesiones, un 54,83 % de las
filas observadas. Por ello tanto el IQR como el MAD ponderados por filas diarias
son cero, aunque la feature no sea constante.

El flag anterior `constant_feature=true` era un bug. El fallback corregido usa
el IQR de los 17 valores únicos transformados:

```text
semantic_transform = asinh
median = 19.372245951277566
IQR diario = 0
fallback = unique_value_iqr
scale = 0.7353047514434969
constant_feature = false
```

La jerarquía queda: IQR diario, MAD escalado, IQR de valores únicos cuando hay
dispersión real y escala 1 solo cuando existe un único valor.

## 2. Explicación exacta de las 59.985 filas

El dataset Tiingo certificado contiene:

```text
15 símbolos × 4.039 sesiones = 60.585 filas
```

El embargo común excluye las primeras 20 sesiones de validation y las primeras
20 de test:

```text
40 sesiones × 15 símbolos = 600 filas excluidas
60.585 - 600 = 59.985 filas benchmark
```

Distribución final:

| Split | Sesiones | Símbolos | Filas | Primer retorno ausente |
|---|---:|---:|---:|---:|
| Train | 2.264 | 15 | 33.960 | 15 |
| Validation | 737 | 15 | 11.055 | 15 |
| Test | 998 | 15 | 14.970 | 15 |

Los 45 primeros retornos de split permanecen como filas con
`truth_available_mask=0`; no se eliminan porque documentan la imposibilidad de
calcular un retorno atravesando una frontera. Las fechas de embargo excluidas
van del 2019-01-02 al 2019-01-30 y del 2022-01-03 al 2022-01-31.

## 3. Observación responsable del round-trip

El antiguo valor `0,00054931640625` se calculaba antes del cast a `float32` y no
auditaba el artefacto persistido. Correspondía a:

```text
ticker = CVX
feature = assets
split = test
decision_date = 2025-11-06
original = 326501000000 USD
restored float64 previo a persistencia = 326500999999.99945 USD
error absoluto = 0.00054931640625 USD
error relativo = 1.6824340698803374e-15
```

El control corregido invierte el `float32` realmente escrito en Parquet. Registra
por separado máximo absoluto, máximo relativo y ratio frente a tolerancia. La
tolerancia es:

```text
abs(error) <= 1e-5 + 5e-6 * abs(original)
```

Tras regenerar, el máximo absoluto corresponde a DVN net income, train,
2015-05-06:

```text
original = -3599000000 USD
restored = -3598992783.38831 USD
error absoluto = 7216.611690044403 USD
error relativo = 2.0051713503874417e-6
ratio de tolerancia = 0.40103426985462964
```

El máximo relativo corresponde a EIX operating cash flow, validation,
2019-10-30: `2.189622771192355e-6`, con ratio de tolerancia
`0.4379245536194964`. Ambos pasan. La atribución completa queda persistida en
`transform_quality.json`.

## Conclusión

La cardinalidad del benchmark era correcta. Se corrigieron dos bugs: la
clasificación falsa de CTRA–OCF como constante y la medición del round-trip antes
del dtype persistido. No cambian splits, features, ventanas, máscaras ni alcance
científico de la ADR 0005.
