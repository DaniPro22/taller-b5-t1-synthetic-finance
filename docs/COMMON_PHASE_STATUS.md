# Estado de la fase común

- Fecha: 2026-08-08
- Rama: `feature/common-generator-interface`
- Base: `develop@e622512435159c5b17719859361281d3e8a4e444`
- PR #10: fusionada con CI Linux/Windows verde; Fase 8 cerrada
- Fase 9: certificada localmente y preparada para PR
- Fase 10: no iniciada

## Fases

| Fase | Estado |
|---|---|
| 0–8 | Terminadas y fusionadas en `develop` |
| 9 — Interfaz generativa común | Certificada en rama; PR pendiente |
| 10 — Método simple compartido | No iniciada |

## Resultado de Fase 9

- ADR 0007 `Accepted`; contrato generativo corregido `2.0.0`.
- Orden inmutable de 28 features con hash
  `393c3eac8b7955887b2429d6e486c9d13251273df5ddb84a33bd1d67aecdd59f`.
- `WindowBatch [B,T,28]`; outputs raw/final `[S,B,T,25]`.
- Cuatro slots neutrales registrados como stubs, sin framework obligatorio.
- Materializador validado con fixture y un índice productivo real de 252
  sesiones, en modo read-only.
- Seeds SHA-256 reproducibles y checkpoint portable con hashes/path safety.
- Smoke certificado: `[2,3,28]` → `[2,2,3,25]` con dos muestras.
- Los tres retornos son conditioning XNYS; no se generan ni se proyectan.
- Instalación limpia Python 3.11 certificada con NumPy 2.4.6 desde el lock;
  `requirements-lock.txt` no requiere cambios.
- La materialización productiva `civil_daily` sigue pendiente; contrato y
  fixtures sí quedan congelados. No se inventaron datos.
- Outputs de certificación locales, ignorados; ninguna muestra productiva.

## Garantías

- ADR 0005 y ADR 0006 permanecen aceptadas e inalteradas.
- Test no puede entrar en fit y bridge no puede entrar downstream.
- PyTorch, TensorFlow, JAX y otros frameworks no son dependencias comunes.
- No se entrenó ningún modelo ni se inició la Fase 10.

## Próxima acción

Abrir y revisar la PR de Fase 9 contra `develop`. Tras CI verde y merge, revisar
y autorizar expresamente el alcance de la Fase 10.
