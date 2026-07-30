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
| 4 — Fundamentales | Activa: propuesta pendiente de aprobación | validación SEC read-only y auditoría train-only terminadas; selección no congelada |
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

Completado en esta subfase:

- seis artefactos SEC revalidados por rutas exactas;
- 3.533 × 137, 95 features, 70 tickers y 73 CIK confirmados;
- quality gate `ELIGIBLE_WITH_WARNINGS`, cero errores y `CERTIFIED`;
- hashes y mtimes sin cambios;
- 14 magnitudes auditadas;
- 43.614 eventos-feature con cero duplicados lógicos;
- ranking calculado exclusivamente con train;
- propuesta no congelada de 6 Energy, 6 Utilities y 10 magnitudes;
- fixtures read-only, train-only y de versiones/restatements.

Warnings principales:

- liabilities total solo cubre 42,9% de eventos train;
- la propuesta sustituye liabilities por capex;
- NOV y HP no tienen eventos en test;
- PCG no tiene eventos en validation;
- validation/test no modificaron el ranking.

Propuesta no congelada:

- Energy: CVX, DVN, OXY, CTRA, NOV y HP;
- Utilities: CNP, D, PCG, PEG, AEE y EIX;
- magnitudes: assets, equity, cash, long-term debt, current assets, current
  liabilities, revenue, net income, operating cash flow y capex.

## Validación local

- `python -m pytest`: 74 passed.
- `ruff check .`: passed.
- `pre-commit run --all-files`: passed.
- `git diff --check`: passed.
- Datos SEC modificados: ninguno; hashes y mtimes sin cambios.
- Outputs fundamentales persistidos: ninguno.
- Configuración fundamental congelada: ninguna.

Continúa sin estar autorizado:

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
