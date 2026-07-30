# Estado de la fase común

- Fecha de actualización: 2026-07-30
- Rama: `feature/common-fundamentals`
- Base de la rama: `d6daace35e49e320163f9be90e33bc32e9fe183a`
- PR abierta para esta rama: ninguna

## Fases

| Fase | Estado | Evidencia |
|---|---|---|
| 0 — Descubrimiento | Terminada y fusionada | ADR 0001 e inventario SEC |
| 1 — Scaffold | Terminada y fusionada | entorno, CLI, CI y configuración |
| 2 — Contratos y calendarios | Terminada y fusionada | schemas, calendarios, PIT, splits y tests |
| 3 — Macro | Cerrada y fusionada | PR #5, merge `d6daace`; ADR 0003 Accepted; 15/15 series certificadas |
| 4 — Fundamentales | Activa: auditoría y propuesta | validación SEC read-only, cobertura train-only y propuesta 12 × 10 pendientes |
| 5 — Mercado y targets | No iniciada | fuera del alcance actual |

No se ha implementado ningún modelo generativo avanzado.

## Fase 3 cerrada

- PR #5 fusionada en `develop` el 2026-07-30.
- CI Linux y Windows finalizó correctamente.
- Registry macro `0.2.0`: 5 globales, 5 Energy y 5 Utilities.
- Política: `release_aware_latest_vintage`.
- Outputs macro locales ignorados:
  - global: 1.476 × 28;
  - Energy: 2.896 × 28;
  - Utilities: 825 × 28.
- No hay datos macro, respuestas raw ni secretos versionados.

## Fase 4 activa

Alcance autorizado de esta subfase:

- revalidar read-only la interfaz SEC certificada;
- auditar 14 conceptos contables candidatos;
- calcular cobertura por ticker y CIK;
- puntuar exclusivamente con train;
- proponer 6 empresas Energy, 6 Utilities y 10 magnitudes;
- preservar filings, amendments y restatements como eventos distintos.

Todavía no está autorizado:

- congelar empresas o magnitudes;
- crear `fundamentals_pilot.yaml` definitivo;
- exportar datasets fundamentales Energy/Utilities;
- imputar, winsorizar o transformar;
- construir paneles diarios o joins con macro;
- iniciar la Fase 5.

## Próxima acción exacta

Revisar y aprobar o corregir la propuesta exacta de 12 empresas y 10
magnitudes fundamentales. Solo después se podrá congelar la configuración y
exportar los datasets nativos Energy y Utilities.
