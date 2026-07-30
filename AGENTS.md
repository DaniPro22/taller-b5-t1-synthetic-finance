# AGENTS.md — Plan maestro definitivo del Taller B5-T1

> **Autoridad:** este archivo es el contrato operativo del repositorio. Codex debe leerlo completo antes de proponer o ejecutar cualquier cambio.
>
> **Finalidad:** construir una única base común para que cuatro integrantes implementen después cuatro modelos generativos distintos sin duplicar datos, decisiones, pipelines, métricas ni modelos financieros.
>
> **Regla principal:** la base común termina antes de implementar los cuatro modelos generativos avanzados. Durante la base común solo se implementará y ejecutará el método simple compartido para demostrar que el sistema completo funciona.
>
> **Continuidad:** este documento debe permitir que otro integrante y otra sesión de Codex continúen el proyecto sin depender del historial del chat, del ordenador del responsable inicial ni de explicaciones verbales.

---

# 0. Esquema definitivo del proyecto, de principio a fin

El proyecto tiene cuatro bloques consecutivos.

## BLOQUE A — FASE COMÚN

La fase común construye y congela todo el sistema experimental:

1. Gobierno del repositorio y entorno reproducible.
2. Contratos temporales y calendarios.
3. Selección y descarga de 15 variables macro.
4. Selección y exportación de 12 empresas y 10 magnitudes fundamentales.
5. Descarga de precios y construcción de targets.
6. Construcción del panel original de referencia.
7. Congelación de splits, transformaciones, ventanas y máscaras.
8. Benchmark con series de verdad diaria.
9. Restricciones macroeconómicas y contables.
10. Interfaz única para modelos generativos.
11. Método simple compartido.
12. Downstream financiero común.
13. Motor de mezclas real/sintético.
14. Métricas, tablas, figuras y trazabilidad.
15. Prueba completa con el método simple.
16. Freeze, tag y handoff.

La fase común **empieza** en el repositorio gobernado, antes de elegir o implementar modelos avanzados.

La fase común **termina** cuando existe el tag:

`v0.1.0-common-base`

y se ha generado el documento:

`docs/HANDOFF_MODELS.md`

A partir de ese momento quedan prohibidos cambios incompatibles en datos, splits, ventanas, targets, interfaz, downstream y métricas sin una decisión transversal aprobada.

## BLOQUE B — FASE INDIVIDUAL

Cada integrante implementa únicamente su modelo:

- Persona 1: generador A.
- Persona 2: generador B.
- Persona 3: generador C.
- Persona 4: generador D.

Cada modelo usa exactamente la base congelada y produce:

- curvas de entrenamiento;
- checkpoints;
- múltiples trayectorias macro diarias;
- múltiples trayectorias fundamentales diarias;
- outputs con el contrato común;
- resultados de smoke tests;
- documentación específica.

Esta fase no se desarrolla en detalle en este documento porque queda fuera de la base común.

## BLOQUE C — FASE FINAL COMÚN

Tras integrar los cuatro modelos:

1. Ejecutar los cuatro generadores con los mismos datos y semillas.
2. Generar macro diaria y fundamentales diarios.
3. Validar propiedades estadísticas, temporales, económicas y contables.
4. Reagregar a frecuencia original.
5. Construir mezclas real/sintético.
6. Entrenar el mismo downstream.
7. Comparar frecuencia original frente a diaria sintética.
8. Comparar cuatro generadores frente al método simple.
9. Generar tablas, figuras y conclusiones.

Esta fase no se desarrolla en detalle en este documento.

## BLOQUE D — ENTREGA

La entrega final contiene:

- repositorio GitHub;
- código reproducible;
- curvas de entrenamiento;
- tablas y gráficas;
- README final;
- PDF de presentación;
- exposición de cinco minutos.

Este documento desarrolla con precisión únicamente el **BLOQUE A — FASE COMÚN**.

---

# 1. Objetivo científico congelado

## 1.1 Pregunta principal

> ¿La generación de trayectorias diarias sintéticas para variables macroeconómicas y fundamentales de empresas Energy y Utilities conserva las propiedades de los datos originales y mejora la predicción financiera frente a utilizar esas variables en su frecuencia nativa?

## 1.2 Dos objetivos distintos

### Objetivo generativo

Evaluar si la representación diaria sintética:

- respeta las observaciones oficiales;
- conserva distribución y dependencia temporal;
- mantiene relaciones entre variables;
- cumple restricciones económicas y contables;
- produce diversidad;
- evita copias y colapso;
- expresa incertidumbre cuando proceda.

### Objetivo financiero

Evaluar si el uso de la representación diaria sintética mejora un modelo financiero frente a la representación original.

Los targets serán:

- principal: volatilidad realizada futura a 20 sesiones;
- secundario: retorno acumulado futuro a 20 sesiones.

Los dos targets se calcularán con la misma población, fechas y splits. Se entrenarán como tareas separadas.

---

# 2. Decisiones arquitectónicas no negociables

## 2.1 Una sola base

Debe existir:

- una selección de variables;
- una selección de empresas;
- un conjunto de fechas;
- unos splits;
- unas transformaciones;
- unas ventanas;
- unas máscaras;
- unos targets;
- un downstream;
- unas métricas;
- un formato de outputs.

Ningún integrante podrá reconstruir estas piezas por su cuenta.

## 2.2 Fuentes canónicas separadas

La ingesta y validación producirán cinco datasets separados:

1. macro global;
2. macro Energy;
3. macro Utilities;
4. fundamentales Energy;
5. fundamentales Utilities.

No se fusionarán durante la descarga.

## 2.3 Panel derivado para downstream

La combinación macro + fundamentales + mercado se hará únicamente al construir el panel de decisión.

El panel será un producto derivado, no la fuente de verdad.

## 2.4 Dos calendarios

- Calendario civil diario: trayectorias macro y fundamentales.
- Calendario NYSE: precios, targets y decisiones financieras.

## 2.5 Panel original antes de paneles sintéticos

Durante la base se construirá primero el panel original.

Los paneles sintéticos de los cuatro modelos avanzados no existen antes del freeze.

La base solo construirá un panel sintético de prueba con el método simple para validar el pipeline.

## 2.6 Dos usos de la generación

### Reconstrucción retrospectiva

Puede usar dos observaciones que delimitan un intervalo. Sirve para medir la calidad de la trayectoria. No puede usarse para simular decisiones anteriores a la segunda observación.

### Generación causal

En una fecha solo usa información disponible hasta esa fecha. Es la única salida sintética autorizada para el downstream financiero causal.

Los dos modos tendrán datasets, manifests y carpetas separados.

---

# 3. Estado actual y punto exacto de continuación

Esta sección debe actualizarse al cerrar cada PR de la fase común.

## 3.1 Estado confirmado

- Fase 0 fusionada en `develop`.
- Fase 1 fusionada en `develop`.
- Fase 2 fusionada en `develop`.
- `develop` contiene contratos, calendarios, joins temporales, splits y tests anti-leakage.
- Rama actual de trabajo: `feature/common-macro-mvp`.
- Checkpoint local de la Fase 3:
  `0246ee4618513a10ffb8e800c5d6602229d1a166`
- El working tree quedó limpio tras el checkpoint.
- No se ha iniciado la Fase 4.
- No se ha implementado ningún modelo generativo avanzado.

## 3.2 Hallazgo de la validación live macro

La implementación inicial intentó recuperar vintages completos de ALFRED como requisito central.

La ejecución live no produjo datos canónicos:

- cuatro series devolvieron HTTP 400;
- seis series devolvieron grids sin valores útiles;
- no se generaron outputs;
- los tests offline sí pasaron.

## 3.3 Decisión de realineación

La reconstrucción completa de vintages históricos no será requisito bloqueante del taller.

La fase macro obligatoria usará:

`release_aware_latest_vintage`

Esto significa:

- historia oficial actual;
- fecha de referencia;
- fecha de publicación cuando la fuente la proporcione;
- lag documentado cuando no exista timestamp histórico;
- flag de precisión;
- advertencia explícita de que no es un panel PIT estricto de primeras publicaciones.

El modo:

`strict_historical_vintages`

se conserva como extensión futura del TFM.

## 3.4 Próxima acción obligatoria

Antes de modificar la Fase 3:

1. crear una nueva ADR de realineación;
2. aprobar la lista definitiva de 15 variables;
3. aprobar fuente, frecuencia, unidad y semántica de cada una;
4. decidir cuáles requieren FRED, EIA u otra fuente oficial;
5. definir los outputs macro nativos;
6. mantener el código PIT existente desacoplado y no bloqueante.

Codex no debe seguir corrigiendo ALFRED completo hasta aprobar esa ADR.

---

# 4. Protocolo de continuidad si cambia el responsable

Para que otro compañero pueda continuar sin contexto adicional, el repositorio deberá mantener siempre estos documentos:

## 4.1 `docs/COMMON_PHASE_STATUS.md`

Debe indicar:

- fase actual;
- rama actual;
- último commit;
- PR abierta;
- tareas terminadas;
- tareas pendientes;
- decisiones bloqueantes;
- comandos ya validados;
- outputs existentes;
- errores conocidos;
- siguiente acción exacta.

Debe actualizarse antes de cerrar cada sesión relevante.

## 4.2 `docs/NEXT_ACTION.md`

Debe contener una única siguiente acción autorizada.

No debe ser una lista general. Debe decir exactamente:

- qué fase;
- qué objetivo;
- qué archivos se permiten modificar;
- qué queda fuera;
- qué validaciones deben ejecutarse;
- cuándo detenerse.

## 4.3 `docs/DECISIONS/`

Toda decisión científica o de contrato se registra mediante ADR.

No se reescriben decisiones aceptadas para ocultar cambios posteriores.

## 4.4 `docs/DATASET_REGISTRY.md`

Debe listar:

- dataset;
- estado;
- ruta;
- fuente;
- cobertura;
- shape;
- hash;
- licencia;
- script de regeneración;
- responsable;
- última validación.

## 4.5 Regla de relevo

Un nuevo responsable debe:

1. leer `AGENTS.md`;
2. leer `COMMON_PHASE_STATUS.md`;
3. leer `NEXT_ACTION.md`;
4. leer las ADR aceptadas;
5. ejecutar diagnóstico y tests;
6. confirmar rama y commit;
7. proponer el plan de la fase pendiente;
8. esperar aprobación antes de implementar.

No debe asumir que el historial del chat está disponible.

---

# 5. Inicio formal de la fase común

La fase común empieza con estas condiciones:

- repositorio único creado;
- `main` y `develop` definidos;
- CI disponible;
- secretos ignorados;
- rutas locales fuera de Git;
- Fases 0–2 integradas;
- ningún modelo avanzado implementado.

En el estado actual estas condiciones ya se cumplen.

La continuación comienza en la Fase 3.

---

# 6. FASE 3 — Selección, descarga y normalización macro

## 6.1 Objetivo

Crear tres datasets macro canónicos en frecuencia nativa:

- global;
- Energy;
- Utilities.

La fase no genera todavía datos diarios sintéticos y no mezcla macro con fundamentales.

## 6.2 Por qué se hace ahora

Los cuatro generadores deben recibir exactamente:

- las mismas 15 variables;
- la misma cobertura;
- los mismos valores;
- las mismas unidades;
- las mismas reglas de agregación.

Si cada integrante descarga sus propias series, la comparación deja de ser válida.

## 6.3 Subfase 3.0 — ADR de realineación

### Qué se hará

Crear una ADR que:

- explique por qué ALFRED PIT completo deja de ser bloqueante;
- defina `release_aware_latest_vintage`;
- conserve `strict_historical_vintages` como extensión;
- separe claramente taller y TFM;
- confirme que macro y fundamentales siguen separados;
- confirme que la generación diaria ocurre después del freeze.

### Por qué

La implementación actual responde a un objetivo más amplio que el taller y bloqueó la descarga.

### Output

Una ADR en estado propuesto, revisada y posteriormente aceptada.

### Criterio de aceptación

No se modifica el pipeline hasta que la ADR esté aceptada.

## 6.4 Subfase 3.1 — Congelar las 15 variables

### Qué se hará

Aprobar exactamente 15 variables repartidas entre:

- globales;
- Energy;
- Utilities.

### Cómo se elegirá

Cada candidata se evaluará por:

- relevancia económica;
- frecuencia semanal, mensual o trimestral;
- cobertura desde aproximadamente 2009;
- fuente oficial o defendible;
- estabilidad de definición;
- disponibilidad reproducible;
- unidad clara;
- semántica de agregación;
- baja redundancia;
- utilidad potencial para Energy y Utilities.

### Regla de equilibrio

La selección debe contener:

- globales de más de una frecuencia;
- Energy semanal y mensual;
- Utilities mensual y, si es viable, otra frecuencia;
- al menos una variable de cada grupo en todos los splits.

### Documento de decisión

Antes de congelar, Codex deberá producir una tabla de candidatos con:

- nombre;
- código;
- fuente;
- frecuencia;
- grupo;
- cobertura;
- unidad;
- publicación;
- agregación;
- nulos;
- limitaciones;
- decisión propuesta.

El responsable aprueba la lista final.

### Criterio de aceptación

No se permite continuar con una lista parcial o implícita.

## 6.5 Subfase 3.2 — Contrato del registry macro

### Qué se hará

Crear un registro único con una fila por variable.

### Campos obligatorios

- identificador interno;
- nombre;
- grupo;
- fuente;
- código;
- frecuencia;
- tipo económico;
- referencia temporal;
- unidad;
- ajuste estacional;
- transformación;
- transformación inversa;
- regla de agregación;
- bounds;
- política de publicación;
- precisión;
- cobertura;
- estado;
- justificación.

### Por qué

El registry controlará descarga, ventanas, constraints, evaluación y reporting.

### Criterio de aceptación

Las 15 filas deben validar el contrato y no tener decisiones ambiguas.

## 6.6 Subfase 3.3 — Diseño de fuentes

### Qué se hará

Asignar una fuente principal y, opcionalmente, una fuente de auditoría a cada variable.

### Reglas

- preferir fuentes oficiales;
- no sustituir silenciosamente;
- no mezclar series con definiciones diferentes;
- no usar una serie solo porque el código sea fácil;
- documentar cambios metodológicos;
- cargar claves desde `.env`;
- no registrar secretos.

### EIA

Para datos EIA se debe:

- descubrir metadata del endpoint;
- fijar ruta, frecuencia, facets y columnas;
- paginar;
- validar unidades;
- guardar la consulta sin API key;
- no asumir timestamps de release inexistentes.

### FRED

Para el modo obligatorio se debe:

- usar observaciones históricas actuales;
- validar metadata;
- tratar `"."` como missing;
- comprobar frecuencia y unidad;
- no exigir output types de vintages completos.

### Criterio de aceptación

Cada variable debe poder descargarse mediante un proceso repetible.

## 6.7 Subfase 3.4 — Ingesta raw

### Qué se hará

Descargar los datos dentro del intervalo aprobado.

### Qué se guardará

- respuesta raw o snapshot equivalente;
- metadata;
- timestamp de descarga;
- parámetros sin secretos;
- hash;
- estado;
- errores.

### Por qué

Permite reproducir y auditar la normalización.

### Criterio de aceptación

Las 15 series deben quedar descargadas o formalmente bloqueadas antes de cerrar la fase.

Una variable bloqueada no puede formar parte del conjunto congelado sin una sustitución aprobada.

## 6.8 Subfase 3.5 — Normalización canónica

### Qué se hará

Convertir las respuestas heterogéneas a un contrato común.

### Cada observación conservará

- serie;
- grupo;
- fuente;
- frecuencia;
- tipo;
- referencia inicial y final;
- publicación o lag aplicado;
- valor;
- unidad;
- ajuste estacional;
- política de vintage;
- precisión;
- quality flag;
- run;
- lineage.

### Qué no se hará

- no interpolar;
- no rellenar a diario;
- no imputar silenciosamente;
- no winsorizar;
- no eliminar outliers automáticamente;
- no mezclar grupos.

### Criterio de aceptación

Todos los valores deben poder volver a su observación raw mediante lineage.

## 6.9 Subfase 3.6 — Disponibilidad release-aware

### Qué se hará

Definir la fecha desde la que cada observación puede entrar en el panel original.

### Jerarquía

1. timestamp oficial;
2. fecha oficial;
3. calendario oficial;
4. lag conservador aprobado;
5. si no es defendible, bloquear.

### Flags obligatorios

- precisión de disponibilidad;
- método;
- vintage policy;
- limitación.

### Por qué

Evita usar una observación antes de su publicación, aunque no resuelva revisiones históricas completas.

### Criterio de aceptación

No habrá fechas inferidas sin documentación.

## 6.10 Subfase 3.7 — Productos de salida

La fase generará:

- macro global nativa;
- macro Energy nativa;
- macro Utilities nativa;
- registry;
- quality report;
- manifest;
- snapshot compartible;
- muestra legible.

No generará panel diario sintético.

## 6.11 Subfase 3.8 — QA macro

Para cada serie:

- filas;
- cobertura;
- nulos;
- duplicados;
- frecuencia observada;
- unidad;
- huecos;
- outliers visibles;
- cambios metodológicos;
- primera y última referencia;
- primera y última disponibilidad;
- cobertura por split;
- restricciones de uso.

## 6.12 Definition of Done de Fase 3

- ADR aceptada.
- 15 variables aprobadas.
- Tres datasets nativos.
- Registry validado.
- QA y manifest.
- Descarga reproducible.
- Secrets protegidos.
- Tests y CI verdes.
- PR fusionada en `develop`.
- `COMMON_PHASE_STATUS.md` actualizado.
- No se inició Fase 4 antes del merge.

---

# 7. FASE 4 — Selección y exportación de fundamentales

## 7.1 Objetivo

Crear un dataset pequeño, trazable y compartible de:

- 12 empresas;
- 10 magnitudes;
- Energy y Utilities;
- frecuencia de filing.

## 7.2 Por qué no copiar el pipeline completo

El módulo SEC original es demasiado grande para el taller.

Los compañeros necesitan:

- el subconjunto;
- el script de exportación;
- el manifest;
- no los 25 GB.

## 7.3 Fuente de verdad

La interfaz certificada se encuentra bajo:

`${SEC_FUNDAMENTALS_ROOT}`

La tabla principal es la interfaz model-ready configurada.

Antes de consumirla se validarán:

- shape certificado;
- contrato;
- allowlist;
- quality gate;
- certificación;
- modo read-only.

## 7.4 Subfase 4.1 — Auditoría de cobertura

### Qué se hará

Calcular por empresa y magnitud:

- eventos;
- fecha inicial y final;
- nulos;
- fiabilidad;
- restatements;
- continuidad de CIK;
- cobertura por split;
- sector.

### Por qué

La selección debe maximizar un panel común, no elegir empresas por notoriedad.

## 7.5 Subfase 4.2 — Selección de 12 empresas

### Regla inicial

- seis Energy;
- seis Utilities.

Solo se desviará si una ADR demuestra insuficiencia de cobertura.

### Criterios

- cobertura extensa;
- eventos fiables;
- ausencia de conflicto sectorial;
- continuidad;
- disponibilidad de las 10 magnitudes;
- diversidad sectorial.

### Output

Manifest con seleccionadas y descartadas cercanas.

### Aprobación

Codex propone. El responsable congela.

## 7.6 Subfase 4.3 — Selección de 10 magnitudes

### Criterios

- cobertura;
- interpretación económica;
- utilidad sectorial;
- capacidad de imponer restricciones;
- combinación de stocks y flujos;
- baja redundancia;
- comparabilidad.

### Lista candidata prioritaria

- activos;
- pasivos;
- patrimonio;
- efectivo;
- deuda a largo plazo;
- activos corrientes;
- pasivos corrientes;
- ingresos;
- beneficio neto;
- flujo de caja operativo.

Podrán sustituirse por capex, FCF, resultado operativo o inventarios mediante decisión explícita.

### Reglas

- ratios derivados no se generan independientemente;
- identifiers y flags no son magnitudes;
- conservar `is_reliable`;
- no imputar;
- no winsorizar.

## 7.7 Subfase 4.4 — Contrato canónico largo

Cada fila conservará:

- ticker;
- CIK;
- sector;
- feature;
- stock o flujo;
- periodo;
- disponibilidad;
- accession;
- formulario;
- valor;
- unidad;
- fiabilidad;
- restatement;
- fuente;
- lineage.

## 7.8 Subfase 4.5 — Exportación compartible

La fase generará:

- dataset seleccionado;
- script de regeneración;
- manifest;
- hash;
- muestra;
- quality report;
- documentación.

Si el archivo es pequeño y la licencia lo permite, se versionará.

Si no, se publicará como release o almacenamiento acordado con verificación de hash.

## 7.9 Definition of Done de Fase 4

- 12 empresas aprobadas.
- 10 magnitudes aprobadas.
- Dataset canónico generado.
- Script reproducible.
- Manifest y QA.
- Datos SEC originales intactos.
- Los cuatro compañeros pueden acceder al subconjunto.
- Tests y CI verdes.
- PR fusionada.
- Estado y siguiente acción actualizados.

---

# 8. FASE 5 — Mercado, targets y calendario de decisión

## 8.1 Objetivo

Crear la verdad financiera que utilizará el downstream.

## 8.2 Universo

Descargar datos para:

- 12 empresas;
- XLE;
- XLU;
- SPY.

## 8.3 Calidad de mercado

Validar:

- calendario;
- precios ajustados;
- splits y dividendos;
- duplicados;
- huecos;
- cobertura;
- retornos extremos;
- alineación de tickers históricos.

## 8.4 Unidad del panel

La unidad recomendada será:

`decision_date × ticker`

La macro será común a todos los tickers.

Los fundamentales serán específicos de ticker.

Las variables de mercado incluirán:

- retorno del ticker;
- volatilidad reciente;
- XLE;
- XLU;
- SPY;
- covariables aprobadas.

## 8.5 Target principal

Volatilidad realizada de las siguientes 20 sesiones.

Debe conservar:

- escala original;
- transformación usada;
- inicio y fin;
- número de sesiones;
- flag de horizonte válido.

## 8.6 Target secundario

Retorno acumulado de las siguientes 20 sesiones.

Debe conservar:

- convención;
- horizonte;
- fechas;
- flag válido.

## 8.7 Reglas anti-leakage

- solo usar precios futuros para construir el target;
- el target nunca entra en inputs;
- eliminar fechas sin horizonte completo;
- misma definición para todos los experimentos.

## 8.8 Definition of Done de Fase 5

- mercado validado;
- targets reproducibles;
- calendario de decisión;
- cobertura por empresa;
- manifest;
- tests;
- PR fusionada.

---

# 9. FASE 6 — Panel original de referencia

## 9.1 Objetivo

Construir el benchmark sin generación diaria.

## 9.2 Macro

En cada fecha de decisión:

- seleccionar la última publicación disponible;
- mantener el valor hasta la siguiente;
- añadir staleness;
- añadir release flag;
- añadir frecuencia;
- añadir precisión;
- conservar missing mask.

## 9.3 Fundamentales

En cada fecha y ticker:

- seleccionar el último filing disponible;
- mantener valores hasta el siguiente;
- añadir staleness;
- añadir filing flag;
- añadir form;
- conservar fiabilidad;
- conservar missing mask.

## 9.4 Importante

Este panel tiene frecuencia diaria porque está indexado por sesiones, pero no afirma tener observaciones macro o contables diarias.

Es un panel de estado conocido:

- step functions;
- masks;
- antigüedad;
- eventos.

## 9.5 Outputs

- panel original;
- diccionario de columnas;
- manifest;
- QA;
- cobertura;
- lineage.

## 9.6 Criterios

- ninguna unión usa futuro;
- no hay duplicados por fecha y ticker;
- targets alineados;
- macro y fundamentales trazables;
- missingness explícita.

## 9.7 Definition of Done de Fase 6

- panel original reproducible;
- controles de disponibilidad;
- cobertura suficiente;
- tests anti-leakage;
- PR fusionada.

---

# 10. FASE 7 — Splits, transformaciones, ventanas y benchmark

## 10.1 Orden obligatorio

1. Congelar splits.
2. Ajustar transformaciones con train.
3. Construir ventanas.
4. Construir máscaras.
5. Congelar benchmark de test.

## 10.2 Splits

Configuración inicial:

- train hasta 2018;
- validation 2019–2021;
- test 2022–2026;
- embargo de 20 sesiones.

Solo se cambiarán mediante ADR si la cobertura conjunta lo exige.

## 10.3 Transformaciones macro

Por variable y según semántica:

- log o diferencias;
- crecimiento;
- estacionalidad;
- escala robusta;
- inversión.

Todo se ajusta solo con train.

## 10.4 Transformaciones fundamentales

Para comparar empresas:

- transformación según signo;
- escalado por ticker y feature;
- ajuste con train;
- inversión exacta;
- conservación de unidades originales para constraints.

## 10.5 Ventanas generativas

La base fijará:

- longitud;
- stride;
- observaciones mínimas;
- orden;
- masks;
- padding;
- covariables;
- static metadata.

## 10.6 Ventanas downstream

Configuración inicial:

- 60 sesiones de lookback;
- 20 sesiones de horizonte.

## 10.7 Benchmark con verdad diaria

### Por qué

No existe verdad diaria para CPI o activos.

### Qué se hará

Seleccionar series realmente diarias y ocultarlas como:

- pseudo-semanales;
- pseudo-mensuales;
- pseudo-trimestrales.

### Qué se congela

- series;
- ventanas;
- fechas observadas;
- fechas ocultas;
- seed;
- hash;
- split.

## 10.8 Definition of Done de Fase 7

- splits congelados;
- scalers train-only;
- ventanas reproducibles;
- masks comunes;
- test manifest congelado;
- benchmark creado;
- fixtures pequeños;
- tests verdes;
- PR fusionada.

---

# 11. FASE 8 — Restricciones económicas y contables

## 11.1 Objetivo

Definir cómo se juzgarán y corregirán las trayectorias.

## 11.2 Macro

Cada variable tendrá una regla:

- endpoint;
- suma;
- promedio;
- índice;
- tasa;
- positividad;
- bounds.

## 11.3 Fundamentales

Distinguir:

- stocks;
- flujos acumulados;
- flujos con signo;
- relaciones contables.

## 11.4 Restricciones mínimas

- activos ≈ pasivos + patrimonio;
- no negatividad cuando proceda;
- consistencia de activos corrientes;
- coincidencia con filing en modo bridge;
- agregación de flujos;
- ratios recalculados.

## 11.5 Raw y projected

Guardar siempre:

- salida raw;
- salida proyectada;
- violación raw;
- violación final;
- coste;
- tolerancia.

## 11.6 Definition of Done de Fase 8

- todas las variables registradas;
- constraints probados;
- tolerancias aprobadas;
- proyección auditable;
- tests verdes;
- PR fusionada.

---

# 12. FASE 9 — Interfaz generativa común

## 12.1 Objetivo

Crear la única frontera que los cuatro integrantes podrán implementar.

## 12.2 Entrada común

Debe incluir:

- valores;
- observed mask;
- target mask;
- deltas;
- fechas;
- dynamic covariates;
- static covariates;
- sector;
- ticker;
- frecuencia;
- tipo económico;
- split;
- constraints;
- metadata.

## 12.3 Salida común

Debe incluir:

- múltiples muestras;
- media;
- cuantiles;
- raw;
- projected;
- historial de entrenamiento;
- checkpoint;
- warnings;
- lineage.

## 12.4 Operaciones obligatorias

- entrenar;
- generar;
- guardar;
- cargar;
- exportar curvas;
- smoke test;
- evaluar.

## 12.5 Stubs

Crear cuatro módulos vacíos contractuales:

- generator A;
- generator B;
- generator C;
- generator D.

No implementar arquitecturas.

## 12.6 Tests de contrato

El mismo test se aplicará a todos:

- shapes;
- seed;
- save/load;
- quantiles;
- lineage;
- run directory;
- prohibición de test durante fit.

## 12.7 Definition of Done de Fase 9

- interfaz congelada;
- cuatro stubs;
- contract tests;
- documentación;
- PR fusionada.

---

# 13. FASE 10 — Método simple compartido

## 13.1 Objetivo

Cumplir el método simple y demostrar end-to-end el contrato antes de repartir modelos.

## 13.2 Modo bridge

- interpolación entre puntos;
- patrón train;
- ruido train;
- constraints.

## 13.3 Modo causal

- último valor conocido;
- dinámica calibrada solo con pasado;
- ruido train;
- constraints.

## 13.4 Evidencia

El método simple deberá producir:

- calibración;
- curva de selección de ruido;
- outputs macro;
- outputs fundamentales;
- muestras múltiples;
- manifests;
- figuras.

## 13.5 Panel sintético simple

Este es el único panel sintético creado antes del freeze.

Sirve para probar:

- almacenamiento;
- constraints;
- downstream;
- mixtures;
- métricas.

No representa los cuatro modelos avanzados.

## 13.6 Definition of Done de Fase 10

- simple funciona en macro;
- simple funciona en fundamentales;
- bridge y causal separados;
- curvas generadas;
- contract tests;
- PR fusionada.

---

# 14. FASE 11 — Downstream financiero común

## 14.1 Objetivo

Congelar una arquitectura válida antes de ver resultados de los modelos avanzados.

## 14.2 Selección de arquitectura

La selección se hará únicamente con:

- datos reales;
- train;
- validation;
- target principal.

Puede compararse un conjunto pequeño y predefinido de candidatos.

La decisión se tomará por:

- media de validation entre seeds;
- estabilidad;
- simplicidad;
- tiempo de ejecución.

Después se congela una arquitectura.

## 14.3 Targets

Se entrenarán dos tareas separadas:

- RV20;
- retorno 20.

## 14.4 Experimento original

Usa:

- panel original;
- masks;
- staleness;
- mercado;
- target.

## 14.5 Experimento sintético

Usa:

- panel sintético;
- mismos market features;
- mismas fechas;
- misma arquitectura;
- mismos targets;
- flags real/sintético;
- incertidumbre.

## 14.6 Igualdad experimental

No cambia entre modelos:

- arquitectura;
- loss;
- optimizer;
- seeds;
- early stopping;
- splits;
- target;
- métricas.

## 14.7 Definition of Done de Fase 11

- arquitectura congelada;
- real-only ejecutado;
- resultados por target;
- manifests;
- curvas;
- tests;
- PR fusionada.

---

# 15. FASE 12 — Motor de mezclas

## 15.1 Unidad

La mezcla se hace sobre ventanas de train.

## 15.2 Ratios

- 100/0;
- 75/25;
- 50/50;
- 25/75;
- 10/90.

## 15.3 Regla principal

El tamaño total permanece constante.

## 15.4 Validation y test

Siempre reales.

## 15.5 Lineage

Cada ventana sintética conservará:

- real de origen;
- run;
- modelo;
- sample;
- seed;
- target;
- fechas;
- hash.

## 15.6 Prueba en base común

La fase común ejecutará mixtures únicamente con el método simple.

## 15.7 Definition of Done de Fase 12

- builder reproducible;
- ratios exactos;
- validation/test reales;
- simple end-to-end;
- tests;
- PR fusionada.

---

# 16. FASE 13 — Métricas, reporting y runs

## 16.1 Calidad diaria

- MAE;
- RMSE;
- error normalizado;
- ACF;
- cross-correlation;
- distribución;
- Wasserstein;
- cuantiles;
- incertidumbre;
- diversidad;
- duplicados;
- mode collapse.

## 16.2 Conservación de frecuencia original

- error de endpoint;
- error de suma;
- error de promedio;
- error de agregación;
- restricciones.

## 16.3 Fundamentales

- identidad contable;
- stocks y flujos;
- no negatividad;
- coherencia por empresa;
- cobertura.

## 16.4 Downstream

- MAE;
- RMSE;
- R²;
- Spearman;
- dirección para retorno;
- resultados por sector;
- resultados por seed.

## 16.5 Runs

Cada run incluye:

- config;
- manifest;
- commit;
- entorno;
- seed;
- historial;
- checkpoint;
- muestras;
- métricas;
- figuras;
- logs.

## 16.6 Figuras base

- calidad de datos;
- masks;
- real frente a simple;
- agregación;
- ACF;
- distribución;
- constraints;
- loss;
- downstream;
- mixtures.

## 16.7 Definition of Done de Fase 13

- tablas maestras;
- figuras reproducibles;
- run registry;
- simple reportado;
- tests;
- PR fusionada.

---

# 17. FASE 14 — Validación end-to-end de la base

## 17.1 Objetivo

Demostrar que el sistema funciona antes de entregar ramas individuales.

## 17.2 Recorrido obligatorio

1. Descargar macro.
2. Exportar fundamentales.
3. Descargar mercado.
4. Crear targets.
5. Crear panel original.
6. Crear splits y ventanas.
7. Crear benchmark.
8. Aplicar constraints.
9. Entrenar método simple.
10. Generar muestras.
11. Crear panel sintético simple.
12. Crear mixtures.
13. Entrenar downstream.
14. Evaluar.
15. Generar tablas y figuras.

## 17.3 Dos niveles

### Smoke

- pocos datos;
- CPU;
- minutos;
- CI.

### MVP

- 15 macro;
- 12 empresas;
- 10 magnitudes;
- periodo completo;
- seeds congelados.

## 17.4 Criterios

- cero secretos;
- cero datos masivos;
- cero futuros en causal;
- outputs reproducibles;
- comandos documentados;
- CI Linux y Windows;
- tests verdes;
- resultados trazables.

---

# 18. FASE 15 — Freeze y handoff

## 18.1 Inicio de freeze

Solo se inicia cuando Fases 3–14 están fusionadas.

## 18.2 Elementos congelados

- 15 macro;
- 12 empresas;
- 10 magnitudes;
- datos de mercado;
- targets;
- calendarios;
- splits;
- transformaciones;
- ventanas;
- masks;
- benchmark;
- constraints;
- interfaz;
- downstream;
- mixtures;
- métricas;
- formato de runs.

## 18.3 Artefactos

- `docs/HANDOFF_MODELS.md`;
- `docs/COMMON_PHASE_STATUS.md`;
- `docs/DATASET_REGISTRY.md`;
- manifests;
- snapshot compartible;
- release si procede;
- tag `v0.1.0-common-base`.

## 18.4 Handoff por modelo

Para cada integrante se documentará:

- rama;
- carpeta editable;
- carpeta prohibida;
- modelo asignado;
- contrato;
- smoke test;
- entrenamiento;
- outputs;
- tests;
- PR;
- seeds;
- curvas.

## 18.5 Final formal de la fase común

La fase común termina cuando:

- CI está verde;
- end-to-end simple funciona;
- tag existe;
- datos están accesibles;
- handoff está completo;
- cuatro stubs están preparados;
- no hay modelo avanzado implementado.

La última salida de Codex será:

> **Base común preparada. Esperando autorización para abrir las cuatro ramas de modelos generativos.**

Después de esa frase, Codex debe detenerse.

---

# 19. Resumen de las fases posteriores, sin desarrollo

## Fase individual

Cada persona implementará su generador usando la base congelada.

No podrá modificar el núcleo.

## Fase final común

Se integrarán los cuatro modelos, se ejecutarán mixtures, se entrenará el downstream y se compararán resultados.

## Entrega

Se cerrarán README, gráficas, tablas, PDF y exposición.

---

# 20. Matriz de cumplimiento del taller

| Requisito | Dónde se cumple |
|---|---|
| Problema financiero | Fase común |
| Datos comunes | Fase común |
| Método simple | Fase común |
| Arquitectura financiera real-only | Fase común |
| Cuatro generadores | Fase individual |
| Curvas de loss | Fase individual |
| Datos sintéticos | Fase individual |
| Mezclas real/sintético | Motor en base; ejecución final |
| Misma arquitectura | Fase común |
| Versiones por dataset | Fase final |
| Comparación | Fase final |
| GitHub reproducible | Todas |
| Tablas y gráficas | Base prepara; final completa |
| README final | Fase final |
| PDF | Fase final |

---

# 21. Regla de trabajo para Codex

Para cada fase común:

1. leer este archivo;
2. leer estado y siguiente acción;
3. inspeccionar repo;
4. proponer plan;
5. listar decisiones;
6. listar archivos;
7. indicar exclusiones;
8. esperar aprobación;
9. implementar;
10. probar;
11. crear PR;
12. esperar revisión;
13. fusionar;
14. actualizar estado;
15. detenerse.

Nunca avanzar automáticamente a la siguiente fase.

---

# 22. Prompt de continuidad para otro compañero

El compañero que retome el proyecto debe abrir Codex y usar este mensaje:

> Lee `AGENTS.md`, `docs/COMMON_PHASE_STATUS.md`, `docs/NEXT_ACTION.md`, `docs/DATASET_REGISTRY.md` y todas las ADR aceptadas. No implementes ningún modelo generativo avanzado. Confirma rama, commit, PR, tests, outputs y fase actual. Resume qué parte de la fase común está terminada, qué falta y cuál es la siguiente acción autorizada. No modifiques archivos hasta que el responsable apruebe tu plan.

---

# 23. Prohibiciones finales

Durante la fase común, Codex no debe:

- implementar los cuatro modelos avanzados;
- elegir variables sin aprobación;
- elegir empresas sin aprobación;
- cambiar targets;
- cambiar splits;
- usar test para tuning;
- mezclar bridge con causal;
- llamar PIT estricto a latest-vintage;
- copiar 25 GB de SEC;
- versionar secretos;
- crear pipelines por integrante;
- avanzar sin PR;
- ocultar warnings;
- continuar basándose solo en el chat.

---

# 24. Definition of Done global de la fase común

## Gobierno

- [ ] Repositorio único.
- [ ] CI Linux/Windows.
- [ ] Dependencias bloqueadas.
- [ ] Secrets protegidos.
- [ ] Estado y continuidad.

## Datos

- [ ] 15 macro.
- [ ] Tres grupos macro.
- [ ] 12 empresas.
- [ ] 10 magnitudes.
- [ ] Mercado.
- [ ] Targets.
- [ ] Manifests.
- [ ] Snapshots compartibles.

## Panel y tiempo

- [ ] Calendario civil.
- [ ] Calendario NYSE.
- [ ] Panel original.
- [ ] Staleness.
- [ ] Masks.
- [ ] Splits.
- [ ] Embargo.
- [ ] Ventanas.

## Generación

- [ ] Benchmark diario.
- [ ] Constraints.
- [ ] Interfaz.
- [ ] Cuatro stubs.
- [ ] Método simple.
- [ ] Panel sintético simple.

## Downstream

- [ ] Arquitectura congelada.
- [ ] RV20.
- [ ] Retorno 20.
- [ ] Real-only.
- [ ] Simple sintético.
- [ ] Mixtures.

## Resultados

- [ ] Métricas.
- [ ] Tablas.
- [ ] Figuras.
- [ ] Run registry.
- [ ] End-to-end smoke.
- [ ] End-to-end MVP.

## Handoff

- [ ] Documentación.
- [ ] Datos accesibles.
- [ ] Tag.
- [ ] Cuatro ramas preparadas.
- [ ] Codex detenido.
