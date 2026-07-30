# Estado de la fase común

- Fecha de actualización: 2026-07-30
- Rama: `feature/common-macro-mvp`
- HEAD aprobado al iniciar la tarea:
  `bb1bb310e11900de43c7953af04e4ad610807259`
- Commit técnico de esta tarea:
  `5930f7d` (`feat(macro): freeze and build 5-5-5 native datasets`)
- PR abierta para esta rama: ninguna

## Fases

| Fase | Estado | Evidencia |
|---|---|---|
| 0 — Descubrimiento | Terminada y fusionada en `develop` | ADR 0001 e inventario SEC |
| 1 — Scaffold | Terminada y fusionada en `develop` | entorno, CLI, CI y configuración |
| 2 — Contratos y calendarios | Terminada y fusionada en `develop` | schemas, calendarios, PIT, splits y tests |
| 3 — Macro | Implementada y certificada localmente; pendiente de PR | ADR 0003 Accepted, registry 5/5/5 congelado y ejecución live completa |
| 4 — Fundamentales | No iniciada | expresamente fuera del alcance actual |

No se ha implementado ningún modelo generativo avanzado.

## Alcance macro congelado

- Periodo común: 2010-01-01 a 2026-01-23.
- Política del taller: `release_aware_latest_vintage`.
- Extensión futura conservada: `strict_historical_vintages`.
- Distribución: 5 globales, 5 Energy y 5 Utilities.
- Frecuencias nativas: 4 semanales, 9 mensuales y 2 trimestrales.
- U06 sustituye a U04 en el conjunto principal.
- No hay interpolación, expansión diaria ni integración con fundamentales.

## Resultado live

La ejecución con Python 3.11 terminó con estado `CERTIFIED`:

| Dataset local ignorado | Shape | Series | SHA-256 |
|---|---:|---:|---|
| `data/processed/macro/native/macro_global_native.parquet` | 1.476 × 28 | 5 | `a75a7adb75b297e39058ce3ae34dc76b3503d9a0e178aed711006c85b7733e76` |
| `data/processed/macro/native/macro_energy_native.parquet` | 2.896 × 28 | 5 | `8e5836d73d4466cc49fd67e6de27019064b3e91448e7d0ab277f03aa5a572b18` |
| `data/processed/macro/native/macro_utilities_native.parquet` | 825 × 28 | 5 | `be8d9241c9fbbc55ea41f93032ef8e344feb65bacc5c27f858f618427c9c7c26` |

También se generaron localmente:

- `data/processed/macro/native/macro_native_quality.json`;
- `data/processed/macro/native/macro_native_manifest.json`.

Los cinco outputs están ignorados por Git. No se persistieron respuestas raw,
datos diarios ni joins con fundamentales. El quality report declara:

- 15 series y cero fallos de descarga;
- 0 nulos canónicos;
- 0 duplicados;
- 0 filas interpoladas;
- 0 filas de frecuencia diaria;
- grupos separados;
- cutoff de disponibilidad aplicado al 2026-01-23.

Advertencias no bloqueantes:

- las referencias mensuales y trimestrales empiezan al cierre de su primer
  periodo nativo, no exactamente el 2010-01-01;
- los últimos periodos legalmente disponibles son anteriores al cutoff;
- Core CPI contiene un valor ausente en la respuesta fuente y, tras excluirlo,
  un hueco mensual dentro de la cobertura observada.

## Validación

- `python -m pytest`: 69 passed.
- `ruff check .`: passed.
- `pre-commit run --all-files`: passed.
- `git diff --check`: passed.
- Ejecución live: `CERTIFIED`, 15/15 series.

## Estado de entrega

- ADR 0003: `Accepted`.
- `configs/data/macro_mvp.yaml`: congelado en registry `0.2.0`.
- Históricos completos: construidos localmente e ignorados.
- Manifest y quality report: construidos localmente e ignorados.
- Datos versionados: ninguno.
- Fase 4: no iniciada.
- Push: pendiente del commit documental final de esta tarea.
- PR: no abierta.
- Merge: no realizado.

## Próxima acción exacta

Abrir la PR de la Fase 3 desde `feature/common-macro-mvp` contra `develop`,
revisar la evidencia de certificación y esperar aprobación antes de fusionar o
iniciar la Fase 4.
