# ADR 0005 — Contrato model-ready, ventanas y benchmark de Fase 7

- Estado: **Accepted**
- Fecha: 2026-07-31
- Decisores: responsable de la base común y equipo B5-T1
- Contrato de referencia: `AGENTS.md`, Fase 7

## Contexto

La Fase 6 produce un panel original wide, point-in-time y sin leakage, pero sus
valores permanecen en unidades nativas. Los cuatro métodos necesitan una única
representación numérica, las mismas ventanas y un benchmark cuya verdad diaria
permita medir reconstrucción bajo observación artificial de baja frecuencia.

## Decisión

1. El diccionario de columnas de Fase 6 es la autoridad de roles. Identifiers,
   labels, lineage, quality, timestamps técnicos y niveles de precios quedan
   fuera de los inputs entrenables.
2. Macro no negativa usa `log1p`; price y ratio usan identidad. Fundamentales
   no negativos usan `log1p`; equity, net income, operating cash flow y capex
   usan `asinh` y conservan signo.
3. Mercado entrenable contiene únicamente log-retorno causal propio,
   log-retorno causal del ETF sectorial y log-retorno causal de SPY. `adjClose`
   se usa una sola vez; no se vuelven a sumar dividendos.
4. Todo scaler usa mediana e IQR de train. Macro y mercado se ajustan por
   feature; fundamentales por ticker y feature. Si IQR es cero se usa MAD
   escalada. Si la repetición diaria de un estado hace cero también el MAD pero
   existen valores distintos, se usa el IQR de valores únicos. Solo la ausencia
   real de dispersión permite escala uno y flag de constante.
5. Los nulos model-ready se representan con valor neutro cero y
   `observed_mask=0`. La no aplicabilidad sectorial conserva
   `applicable_mask=0` y nunca se trata como missing imputable.
6. Se usan las fechas y el embargo de 20 sesiones de
   `configs/splits/default.yaml`. Diferencias, retornos y ventanas no cruzan
   splits. Validation y test no participan en fit.
7. Ventanas generativas: 252 sesiones, stride 20, sin padding. Ventanas
   downstream: 60 sesiones, stride 1, sin padding y target válido en el final.
   Solo se persisten índices y metadata.
8. El benchmark usa log-retornos de las 12 empresas, XLE, XLU y SPY. Sus
   máscaras conservan la última sesión semanal, mensual o trimestral.
9. La verdad diaria se guarda separada de los inputs enmascarados. Las máscaras
   de test quedan congeladas con seed `20260731`, hashes y manifest.
10. La implementación usa NumPy/Pandas y no añade scikit-learn.

## Consecuencias

- Todos los métodos reciben transformaciones, máscaras y ventanas idénticas.
- Los parámetros son reproducibles e invertibles y no usan futuro.
- El valor cero model-ready no implica observación: las máscaras son parte
  obligatoria del contrato.
- La limitación latest-vintage macro y la staleness fundamental permanecen
  visibles; esta fase no las corrige ni imputa.
- Los outputs completos son locales e ignorados; Git conserva configuración,
  código, manifests documentales y fixtures pequeños.

## Alternativas rechazadas

- Ajustar scalers con todo el periodo.
- Usar niveles raw/adjusted como inputs.
- Añadir indicadores técnicos.
- Forward-fill o interpolar missing.
- Materializar tensores completos antes de congelar la interfaz generativa.
- Regenerar máscaras de test durante tuning.
- Añadir scikit-learn para operaciones implementables con NumPy/Pandas.

## Condición de aceptación

La aprobación humana explícita incluida en el inicio de Fase 7 permite dejar
esta ADR en `Accepted`. Cualquier cambio posterior de fechas, embargo,
transformaciones, ventanas, máscaras, benchmark o seed requiere una nueva ADR.
