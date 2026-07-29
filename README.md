# Taller B5-T1 — Synthetic Finance

Base común reproducible para comparar generación condicional de series
financieras sintéticas en la predicción point-in-time de volatilidad realizada
a 20 sesiones de un portfolio Energy–Utilities.

## Estado

El proyecto está en **Fase 0: descubrimiento**.

- No están implementados Conditional TimeGAN, Conditional TimeVAE ni difusión.
- No está implementado todavía el pipeline común.
- Las decisiones vinculantes se encuentran en `AGENTS.md`.
- La Fase 1 no puede comenzar hasta aprobar la ADR 0001 y cerrar los bloqueos
  documentados en `docs/DISCOVERY_INVENTORY.md`.

## Flujo de integración

- `main`: versión estable.
- `develop`: integración de la base común.
- `feature/common-*`: ramas temporales de construcción de la base.
- `model/*`: se crearán únicamente desde el tag `v0.1.0-common-base`.

## Datos

Los datos completos, cachés SEC, bases DuckDB, secretos y checkpoints no se
versionan. El repositorio contendrá adaptadores, contratos, manifests y muestras
pequeñas reproducibles.

## Próximo paso

Revisar la PR de `feature/common-discovery`, resolver las decisiones abiertas y
autorizar explícitamente la Fase 1.
