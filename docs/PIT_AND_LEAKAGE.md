# Point-in-time y controles de leakage

## Invariante central

Toda observación unida a una decisión debe cumplir:

```text
source_available_at_ts <= decision_timestamp
```

El helper `pit_asof_join` realiza exclusivamente un `asof` hacia atrás, por
`available_at_ts`, conserva el orden original de decisiones y ejecuta
`assert_no_pit_leakage` sobre el resultado.

Se rechazan expresamente como timestamps de disponibilidad:

```text
date
period_end
reference_date
reference_end
```

Los empates de una misma clave y timestamp se consideran ambiguos. El
adaptador debe resolverlos mediante una regla de revisión explícita antes del
join; nunca mediante el orden accidental de las filas.

En el estado macro diario, una fecha de release puede revisar varios periodos.
La tabla larga conserva todas esas filas; para el estado `last_known_value` se
elige explícitamente el periodo de referencia más reciente de ese release.

## Precisión `date_only`

Cuando una fuente solo ofrece fecha, `conservative_date_available_at` asigna
el último nanosegundo del día en `America/New_York` y convierte el resultado a
UTC. Así, el dato no se hace visible durante esa misma sesión.

## Calendarios

- `calendar_day`: todos los días civiles, incluidos fines de semana y
  festivos.
- `NYSE`: sesiones XNYS oficiales con apertura, cierre y
  `decision_timestamp` en UTC.

El calendario NYSE usa `exchange-calendars`; no aproxima festivos bursátiles
mediante el calendario federal estadounidense. Los cambios de DST y cierres
tempranos quedan reflejados en el schedule oficial de la librería bloqueada.

## Splits y embargo

Las fechas aprobadas viven únicamente en `configs/splits/default.yaml`.
La asignación es cronológica y nunca aleatoria.

El embargo de 20 sesiones se aplica de forma determinista a las primeras 20
sesiones NYSE de validación y test. Esas filas reciben `split="embargo"` y no
pueden usarse para fit, tuning o evaluación. Se conservan las fechas nominales
aprobadas de cada partición y se crea una separación operativa frente a la
partición anterior.

`embargo` es una etiqueta operacional intermedia. Las tablas canónicas cuyo
contrato admite únicamente `train`, `validation` y `test` deben excluir esas
filas antes de validarse o persistirse.

En fases posteriores, las ventanas y etiquetas deberán además demostrar que
ningún intervalo de features o target cruza una frontera de split.

## Ejemplo

```python
joined = pit_asof_join(
    decisions,
    observations,
    decision_time_col="decision_timestamp",
    available_time_col="available_at_ts",
    by="series_id",
)
```

Los tests de regresión cubren filings no visibles antes de publicación,
timestamps naive, joins por fechas prohibidas, disponibilidad futura,
festivos NYSE, DST, cierres tempranos y splits intercalados.

## Aplicación en el panel original

Macro se une hacia atrás por `available_at_ts`. Fundamentales aplican una
selección en dos niveles dentro de cada `(ticker, cik, feature_id)`:

1. máximo `period_end` entre versiones disponibles en la decisión;
2. máximo `(available_at_ts, version_number, accession_number)` dentro de ese
   periodo.

Esta regla impide que un amendment o restatement tardío de un periodo antiguo
reemplace el estado de un periodo posterior ya conocido. El evento tardío sigue
produciendo un `filing_flag` de una sesión para mantener trazabilidad.

Los flags de macro y filing valen uno solo en la primera sesión que puede
consumir la publicación. El carry-forward del estado no mantiene el flag activo.
El quality gate recorre todas las columnas de disponibilidad y exige cero casos
con `available_at_ts > decision_timestamp` y cero staleness negativa.

## Aplicación en transformaciones, ventanas y benchmark

- Todos los parámetros de transformación y escalado se ajustan exclusivamente
  con filas `split=train` y observadas/aplicables.
- Los retornos de mercado se calculan dentro de cada `(ticker, split)`; el
  primer valor de cada partición queda ausente.
- Las primeras 20 sesiones de validation y test se excluyen de los índices de
  ventanas conforme al embargo congelado.
- Ninguna ventana puede contener más de un split y los labels se referencian
  fuera del registro de features.
- Los 720 labels inválidos permanecen en el panel transformado, pero no pueden
  ser endpoints de ventanas downstream.
- Las máscaras dependen solo del calendario. La verdad oculta se guarda en otro
  Parquet y el input oculto contiene cero más `observed_mask=0`.
- El manifest de test congelado impide regenerar máscaras durante tuning.

## Aplicación en restricciones económicas

- `causal_nowcast` rechaza la petición completa si contiene un anchor con
  `available_at_ts > as_of_timestamp`; no lo ignora silenciosamente.
- Un total mensual o trimestral solo puede imponerse en causal después de su
  publicación. El próximo release o filing no puede cerrar el periodo actual.
- `bridge_reconstruction` puede usar ambos extremos, queda marcado como
  retrospectivo y un guard impide entregarlo al downstream causal.
- Sumatorias y promedios usan días civiles consecutivos. No se compactan gaps
  ni se sustituyen por sesiones bursátiles.
- Missing y `applicable_mask=0` no se proyectan. Una agregación que necesite un
  día no observado/no aplicable falla de forma visible.
- La inversión de transforms ocurre antes de aplicar constraints, evitando que
  una igualdad en espacio escalado se confunda con una igualdad económica.

## Aplicación en la interfaz generativa

- El materializador rechaza índices que mezclen splits y no carga test cuando
  `for_fit=true`.
- `fit` acepta train y opcionalmente validation; test se rechaza antes de
  invocar código de un framework.
- Causal valida anchors contra `as_of_timestamp`; bridge no entra downstream.
- Calendario y modo son obligatorios en batch, contexto, output y checkpoint.
- Feature order, timestamps y hashes se validan antes y después del muestreo.
- El conditioning batch es inmutable; solo la capa común invierte transforms y
  aplica constraints.

## Aplicación en el baseline simple

- La dinámica se ajusta sobre releases y filings oficiales deduplicados de
  train, nunca sobre valores repetidos por sesiones o ventanas solapadas.
- Validation solo selecciona un multiplicador de ruido de una rejilla fija con
  errores de próximos eventos oficiales; test se rechaza durante fit.
- En causal, todo anchor o aggregate debe estar publicado antes del
  `as_of_timestamp`; no existe extremo derecho futuro.
- Un carry de retorno XNYS en día civil es contexto conocido, no un retorno
  inventado: el flag de nueva observación permanece a cero y aumenta staleness.
- Bridge se etiqueta y almacena aparte, y el guard contractual impide usarlo
downstream.

## Guard downstream de test sellado

Fase 11 separa metadata estructural de valores. `metadata_only` puede consultar schema, tipos,
hashes y cardinalidad certificada. Los lectores de filas usan `pyarrow.dataset` con predicado de
split antes de la conversión a Pandas y vuelven a validar los splits materializados.

El guard central bloquea test en dataset, transformaciones de labels, scalers, fit, early stopping,
selección, adapter sintético, predicción, evaluación y escritura. El estado es
`sealed_not_evaluated`. El adapter sintético exige `causal_nowcast`,
`generation_as_of_timestamp <= decision_timestamp` y
`max_available_at_used <= decision_timestamp`; bridge queda prohibido downstream.
