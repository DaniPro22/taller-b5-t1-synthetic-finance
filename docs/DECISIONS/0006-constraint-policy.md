# ADR 0006 — Política de restricciones económicas y contables

- Estado: **Accepted**
- Fecha: 2026-08-08
- Decisores: responsable de la base común y equipo B5-T1
- Contrato de referencia: `AGENTS.md`, Fase 8

## Contexto

La Fase 7 dejó una representación model-ready reversible, pero todavía no
existía una política única para llevar una trayectoria a unidades originales,
comprobar su semántica y proyectarla sobre observaciones oficiales. La auditoría
de Fase 8 confirmó un mapping inequívoco para las 15 variables macro y las diez
magnitudes fundamentales congeladas.

El conjunto fundamental no contiene total liabilities. Calcular
`assets - equity` no aporta una medición independiente y convertir esa igualdad
en constraint sería tautológico.

## Decisión

1. Toda restricción se aplica en unidades originales y en `float64`. Si el input
   está transformado o escalado se invierte antes y solo se vuelve a transformar
   después de la proyección.
2. Siempre se conservan valores raw y projected, residual antes y después,
   coste, tolerancia, warnings, modo y lineage. No existe clipping silencioso.
3. Las agregaciones usan días civiles consecutivos, no sesiones bursátiles.
4. `bridge_reconstruction` puede usar anchors a ambos lados, queda etiquetado
   como retrospectivo y está prohibido para downstream causal.
5. `causal_nowcast` rechaza cualquier anchor con
   `available_at_ts > as_of_timestamp`. Sin publicación conocida solo se
   aplican bounds y reglas estructurales que no necesitan futuro.
6. Macro usa únicamente `stock_endpoint`, `flow_sum`, `flow_average` o
   `reference_value` según `configs/data/macro_mvp.yaml`. CPI, PPI, índices y
   ratios no reciben agregaciones ficticias. El precio eléctrico mensual usa
   `flow_average` porque su definición oficial es average revenue per kWh.
7. Stocks fundamentales usan endpoint; los cuatro flujos trimestrales usan suma
   civil solo en bridge o cuando el anchor ya es conocido en causal. Equity,
   net income, operating cash flow y capex admiten signo. Capex nunca usa valor
   absoluto.
8. Missing y `applicable_mask=0` no se proyectan como valores observados.
9. Las tolerancias combinan resolución de fuente y error relativo:
   `abs_tol + rel_tol * max(1, abs(anchor))`. Se registran por variable y no se
   ajustan con validation o test.
10. `implied_liabilities = assets - equity` es diagnóstico no entrenable: no
    modifica inputs, no es output obligatorio y solo produce warnings. No se
    crea liabilities ni se impone `assets = liabilities + equity`.

## Consecuencias

- Las 25 variables tienen una política reproducible y auditable.
- Bridge permite reconstrucción retrospectiva, pero no puede contaminar el
  downstream causal.
- Una incompatibilidad, un anchor futuro o una no convergencia son errores
  visibles; no se ocultan mediante clipping o tolerancias amplias.
- La coherencia contable es deliberadamente parcial: no se afirma validar una
  identidad completa sin liabilities independiente.
- Esta ADR no define interfaces de generadores ni autoriza datos sintéticos;
  ambas materias corresponden a fases posteriores.

## Alternativas rechazadas

- Proyectar en espacio escalado.
- Usar una tolerancia única para todas las unidades.
- Repartir flujos mensuales o trimestrales sobre calendario NYSE.
- Usar publicaciones futuras como hard constraints causales.
- Crear liabilities o corregir assets/equity con una identidad tautológica.
- Aplicar clipping sin warning, residual y coste.

## Evidencia de aceptación

La auditoría 25/25 no encontró contradicciones entre semántica, unidad,
transformación y aggregation constraint. Quince fixtures deterministas cubren
endpoints, sumas, promedios, referencias, bounds, signo, capex negativo,
missing, no aplicabilidad, bridge, causal, anchor futuro, inversión de
transformaciones, incompatibilidades y diagnóstico contable.

