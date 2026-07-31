# Benchmark diario enmascarado

## Objetivo

El benchmark proporciona verdad diaria observable para evaluar en fases futuras
la reconstrucción de datos ocultos. Usa retornos logarítmicos causales de
`adjClose` para CVX, DVN, OXY, CTRA, OKE, HAL, CNP, D, PEG, AEE, EIX, AEP, XLE,
XLU y SPY. No entrena ni ejecuta ningún generador.

## Máscaras deterministas

Las tres reglas se construyen desde el calendario de sesiones:

- pseudo-weekly: última sesión de cada semana;
- pseudo-monthly: última sesión de cada mes;
- pseudo-quarterly: última sesión de cada trimestre.

La fila conservada recibe `observed_mask=1`; las demás reciben valor de input 0
y `observed_mask=0`. No se interpola ni se hace forward-fill. La verdad escalada
se persiste exclusivamente en `benchmark_truth_daily.parquet`; el artefacto
`masked_daily_benchmark.parquet` no contiene columnas de verdad ni retorno.
Las primeras 20 sesiones de validation y test se excluyen por el embargo común;
el test operativo comienza el 2022-02-01.

## Resultados

| Máscara | Split | Filas | Visibles | Ocultas |
|---|---|---:|---:|---:|
| Weekly | train | 33.960 | 7.050 | 26.910 |
| Weekly | validation | 11.055 | 2.295 | 8.760 |
| Weekly | test | 14.970 | 3.120 | 11.850 |
| Monthly | train | 33.960 | 1.620 | 32.340 |
| Monthly | validation | 11.055 | 525 | 10.530 |
| Monthly | test | 14.970 | 720 | 14.250 |
| Quarterly | train | 33.960 | 540 | 33.420 |
| Quarterly | validation | 11.055 | 180 | 10.875 |
| Quarterly | test | 14.970 | 255 | 14.715 |

El seed común `20260731` queda registrado para muestreo auxiliar futuro, pero
las máscaras principales no dependen de aleatoriedad.

## Test congelado

`benchmark_test_manifest.json` registra series, fechas, esquema, seed, hashes y
conteos por serie. Su identidad congelada es:

```text
64b652e6316806e082fea737d6147cd915e4e9c68d07d20060b4c8737029fbc9
```

Una reconstrucción con un hash distinto se rechaza, evitando regenerar el test
durante tuning.

## Outputs locales ignorados

```text
data/processed/benchmark/benchmark_truth_daily.parquet
data/processed/benchmark/masked_daily_benchmark.parquet
data/processed/benchmark/benchmark_masks.parquet
data/processed/benchmark/benchmark_test_manifest.json
data/processed/benchmark/benchmark_quality.json
data/processed/benchmark/benchmark_manifest.json
```

Construcción reproducible:

```powershell
python -m synthfinance.cli build-masked-benchmark
```
