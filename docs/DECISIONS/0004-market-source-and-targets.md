# ADR 0004 — Fuente de mercado y contrato de targets

- Estado: **Accepted**
- Fecha: 2026-07-31
- Decisores: responsable de la base común y equipo B5-T1
- Contrato de referencia: `AGENTS.md`, secciones 2, 3, 8 y 15

## Contexto

La Fase 5 necesita precios diarios reproducibles para las doce empresas del
piloto fundamental y tres benchmarks. Las etiquetas deben representar
volatilidad y retorno futuros sin introducir precios posteriores en las
features de la fecha de decisión. También deben resolverse correctamente
dividendos, splits, cambios de ticker, sesiones ausentes y fronteras de los
splits cronológicos.

La auditoría mínima de Tiingo End-of-Day del 2026-07-31 confirmó metadata y
dos muestras de cinco sesiones para los 15 símbolos propuestos. Todos cubren
el inicio común 2010-01-01 y el cutoff 2026-01-23. La API devolvió los campos
raw, ajustados, dividendos y splits esperados. No se descargó ningún historial
completo ni se persistieron respuestas.

## Decisión propuesta

1. Usar Tiingo End-of-Day como proveedor productivo de mercado para el taller.
2. El universo será CVX, DVN, OXY, CTRA, OKE, HAL, CNP, D, PEG, AEE, EIX,
   AEP, XLE, XLU y SPY. Solo las doce empresas tendrán targets; los ETF serán
   benchmarks y futuras covariables.
3. El periodo será 2010-01-01 a 2026-01-23, inclusive.
4. Conservar OHLCV raw, OHLCV ajustado, `adjClose`, `divCash` y
   `splitFactor`. El nivel ajustado no podrá usarse después como feature sin
   una transformación; sí podrán usarse retornos calculados causalmente.
5. `adjClose` será el precio de total return para calcular labels, sujeto a
   verificación de calidad y lineage del proveedor.
6. La decisión de la sesión `t` ocurre un segundo después del cierre oficial
   del calendario común XNYS/XNAS. El campo date-only del proveedor identifica
   la sesión y nunca se usa como hora de decisión.
7. El target principal será:

   ```text
   RV20_t = sqrt((252 / 20) * sum(r[t+j]^2, j=1..20))
   r[t+j] = log(total_return_price[t+j] / total_return_price[t+j-1])
   ```

8. El target secundario será:

   ```text
   future_total_return_20d =
       total_return_price[t+20] / total_return_price[t] - 1
   ```

9. Un target será inválido si el horizonte no contiene exactamente las 20
   sesiones siguientes, falta un precio en `t..t+20`, aparece un precio no
   positivo, o el horizonte cruza train, validation o test. Las 20 últimas
   sesiones quedan inválidas.
10. No se hará forward-fill ni interpolación de precios o targets. El motivo
    de invalidez permanecerá explícito.
11. `decision_timestamp`, timestamp de mercado, `download_timestamp` y
    lineage de la solicitud se almacenarán como conceptos separados.
12. La API se autenticará mediante secreto local y los errores/logs
    eliminarán la clave.
13. No se redistribuirán datos completos. Cada integrante los regenerará con
    su propia `TIINGO_API_KEY`, salvo autorización escrita posterior de la
    licencia.
14. `CTRA` se descargará únicamente bajo el símbolo actual porque Tiingo
    entrega una historia continua desde 1990. `COG` se conserva como antiguo
    ticker documental del mismo CIK hasta 2021-09-30, pero no se consulta ni
    concatena: actualmente Tiingo lo resuelve como otra entidad.

## Consecuencias

### Positivas

- Los quince símbolos comparten proveedor, esquema y ventana temporal.
- Los targets tienen una definición matemática única y auditable.
- El calendario oficial cubre festivos y cierres tempranos.
- Gaps y fronteras no se ocultan mediante imputación.
- La separación entre fecha de sesión, decisión y descarga evita leakage
  temporal y confusión de lineage.

### Costes y riesgos

- Tiingo requiere una clave por integrante y aplica límites de uso variables.
- La reproducibilidad exacta depende de snapshots o hashes, porque el proveedor
  puede corregir datos históricos.
- El dataset ajustado delega en Tiingo la metodología de ajustes.
- `CTRA` incorpora historia de la entidad predecesora bajo el símbolo actual;
  debe conservarse el alias documental y el CIK para interpretar el lineage.
- La licencia impide asumir que se pueden compartir los históricos completos.
- El calendario XNYS común se aplicará también a AEP, que Tiingo identifica en
  NASDAQ; esta es una convención experimental común, no una afirmación sobre
  su mercado de cotización.

## Alternativas rechazadas por ahora

1. **yfinance como fuente productiva.** No ofrece el contrato ni la política
   de uso aprobados para esta base.
2. **Concatenar automáticamente COG y CTRA.** `COG` es ambiguo en Tiingo y
   podría unir entidades distintas.
3. **Forward-fill de sesiones ausentes.** Fabricaría precios y labels.
4. **Permitir horizontes que crucen splits.** Contaminaría la evaluación
   cronológica.
5. **Redistribuir un snapshot sin revisar la licencia.** No está autorizado.

## Evidencia de aceptación

El responsable aprobó explícitamente:

- proveedor y licencia operativa;
- los 15 símbolos y sus identidades;
- tratamiento documental de `CTRA`/`COG`;
- semántica raw, adjusted y total return;
- fórmulas, calendario, fronteras y gaps;
- política de regeneración individual.

La comparación 2010-01-01–2026-01-23 produjo 4.039 sesiones por calendario,
cero diferencias de sesión y cero diferencias de apertura/cierre. La Fase 5
queda autorizada; la Fase 6 sigue fuera de alcance hasta merge.
