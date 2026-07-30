# Piloto fundamental nativo — Fase 4

## Estado certificado

- Registry: `configs/data/fundamentals_pilot.yaml` `1.0.0`
- Registry hash:
  `b812a589e3b31b98e9264416f89d82fdf82a909304f858e1eeac5c4a86fc0916`
- Run: `fundamentals-pilot-962a4c002e418b20`
- Periodo: 2010-01-01 a 2026-01-23
- Fuente: interfaz SEC certificada, acceso read-only
- Frecuencia: evento de filing trimestral; no diaria
- Estado: `CERTIFIED`

## Outputs locales ignorados

| Archivo | Shape | SHA-256 |
|---|---:|---|
| `data/processed/fundamentals/native/fundamentals_energy_native.parquet` | 3.456 × 30 | `679bf4e5a1ef037bb946bb87dc369c5e848c2b4860e17c71c025cd59d329f343` |
| `data/processed/fundamentals/native/fundamentals_utilities_native.parquet` | 3.531 × 30 | `53a24cbb7295ee908038e007faa940a7c68f3494e7fdca23ca10669288a7e982` |
| `data/processed/fundamentals/native/fundamentals_native_quality.json` | 120 controles empresa-feature | `9f3fef8fd65bdaf17f19996e857fe1c543e2c452f7564fbe56c0b8a76800a34b` |
| `data/processed/fundamentals/native/fundamentals_native_manifest.json` | manifest | `7c9720509823c231b52bdec046aa7577b5ae4b44e24f855a48e788e24dfcab1e` |

La muestra versionable
`data/sample/fundamentals_pilot_sample.csv` contiene 120 filas públicas,
una por empresa y feature, sin rutas locales. SHA-256:
`0035099d25537a2aae968b9e46bc588589b35a06093d1b6c486a98931b4547f0`.

## Cobertura por empresa

| Sector | Ticker | Filas | Train | Validation | Test | Cobertura media | Gaps |
|---|---|---:|---:|---:|---:|---:|---:|
| Energy | CTRA | 521 | 280 | 101 | 140 | 100,00% | 53 |
| Energy | CVX | 595 | 350 | 100 | 145 | 100,00% | 10 |
| Energy | DVN | 580 | 318 | 104 | 158 | 100,00% | 50 |
| Energy | HAL | 546 | 340 | 90 | 116 | 99,38% | 48 |
| Energy | OKE | 589 | 322 | 111 | 156 | 100,00% | 40 |
| Energy | OXY | 625 | 350 | 119 | 156 | 100,00% | 5 |
| Utilities | AEE | 606 | 334 | 112 | 160 | 100,00% | 24 |
| Utilities | AEP | 548 | 309 | 98 | 141 | 100,00% | 79 |
| Utilities | CNP | 596 | 308 | 118 | 170 | 100,00% | 44 |
| Utilities | D | 558 | 338 | 96 | 124 | 100,00% | 22 |
| Utilities | EIX | 620 | 337 | 126 | 157 | 100,00% | 20 |
| Utilities | PEG | 603 | 325 | 118 | 160 | 100,00% | 28 |

La cobertura se calcula sobre eventos de la interfaz dentro de cada split. Los
gaps son periodos trimestrales sin observación nativa entre la primera y la
última observación y no se rellenan.

## Cobertura por magnitud

| Feature | Filas | Train | Validation | Test | Cobertura media | Gaps | Negativos |
|---|---:|---:|---:|---:|---:|---:|---:|
| assets | 756 | 417 | 145 | 194 | 100,00% | 3 | 0 |
| equity | 756 | 417 | 145 | 194 | 100,00% | 3 | 1 |
| cash | 716 | 413 | 128 | 175 | 100,00% | 36 | 0 |
| long_term_debt | 667 | 409 | 114 | 144 | 99,48% | 29 | 0 |
| current_assets | 756 | 417 | 145 | 194 | 100,00% | 3 | 0 |
| current_liabilities | 756 | 417 | 145 | 194 | 100,00% | 3 | 0 |
| revenue | 639 | 356 | 107 | 176 | 100,00% | 92 | 0 |
| net_income | 632 | 344 | 115 | 173 | 100,00% | 123 | 77 |
| operating_cash_flow | 671 | 349 | 130 | 192 | 100,00% | 88 | 12 |
| capex | 638 | 372 | 119 | 147 | 100,00% | 43 | 4 |

La tabla completa empresa × magnitud × split vive en el quality local ignorado.
Existen combinaciones sin filas en un split concreto —por ejemplo long-term
debt de CVX—, pero todas las empresas poseen eventos fundamentales utilizables
en train, validation y test. Esos missing son válidos, se documentan y se
enmascararán en fases posteriores.

## Quality gates

- 12 empresas exactas, con distribución 6/6;
- 10 magnitudes exactas y allowlisted;
- CIK como texto y timestamps UTC;
- cero duplicados de clave lógica;
- cero imputaciones, interpolaciones y filas diarias;
- Energy y Utilities separados;
- 36 amendments y 1 restatement preservados;
- cero valores exportados nulos y cero flags unreliable;
- 598 repeticiones idénticas de estado PIT colapsadas y declaradas;
- hashes y mtimes de los seis artefactos SEC sin cambios;
- outputs ignorados por Git.

Los ausentes no se convierten en filas inventadas: se expresan mediante
cobertura, gaps y la máscara que se construirá posteriormente.

## Bundle local

El bundle ignorado se encuentra en:

```text
data/processed/fundamentals/bundle/fundamentals-pilot-1.0.0/
```

Contiene los dos Parquet, quality, manifest, registry, README y
`SHA256SUMS.txt`. Tras merge y CI verde se recomienda un GitHub Release privado
o almacenamiento compartido externo con verificación SHA-256. Nunca se
distribuirán la caché SEC, DuckDB ni el pipeline fuente de 25 GB.

## Reproducción

```powershell
python -m synthfinance.cli build-fundamentals-pilot
```

El comando resuelve exclusivamente las seis rutas configuradas, vuelve a
certificar la fuente y aborta si cambia un hash, falla un gate o alguna empresa
carece de eventos utilizables en un split completo.
