# Contribución

## Antes de empezar

Leer [START_HERE](START_HERE.md), [AGENTS](../AGENTS.md), [TEAM_HANDOFF](TEAM_HANDOFF.md) y las ADR aplicables. Confirmar `develop` actualizado, working tree limpio y autorización del alcance.

La instalación normativa usa `requirements-lock.txt` y después
`pip install --no-deps --editable .`, tal como ejecutan bootstrap y CI. PyTorch
CPU se instala aparte solo cuando el cambio downstream lo requiere; no usar
extras no bloqueados como sustituto del lock.

## Ramas

- `docs/*`: documentación y gobierno.
- `fix/*`: correcciones acotadas.
- `model/generator-a` … `model/generator-d`: implementación individual desde el tag/commit aprobado.
- Cambios comunes: rama dedicada acordada por el equipo.

Nunca modificar `develop` directamente ni reutilizar ramas cerradas. Los cuatro nombres de slot son neutrales; no asignan arquitectura.

El coordinador humano asigna cada slot y registra owner/arquitectura en un
issue de coordinación o en la primera PR individual. La reserva no modifica
configs ni el contrato; no se puede tomar un slot reservado o editar el de
otro integrante.

## Cambios comunes e individuales

Una PR individual puede tocar su slot, sus tests, configuración específica nueva y documentación. No puede cambiar contrato 2.0.1, datasets, splits, transforms, constraints, downstream u otros slots.

Si hace falta modificar la base, abrir un issue y separar el cambio común en otra PR. No fijar cinco ratios por defecto ni introducir trabajo individual en infraestructura compartida.

## Validación mínima

```powershell
python -m pytest
python -m synthfinance.cli validate-downstream-contract --fixture-safe
python -m ruff check .
python -m ruff format --check .
pre-commit run --all-files
git diff --check
```

Añadir validadores específicos en proporción al cambio. No ejecutar pipelines o entrenamientos sin autorización.

El flag `--fixture-safe` es la gate offline de estructura y no certifica datos
reales. La certificación local `DATASET_CERTIFIED` usa el mismo comando sin el
flag y debe fallar si no existen sus artefactos; nunca se acepta un fallback.

## PR

La descripción debe incluir alcance, exclusiones, contratos afectados, evidencia de tests, riesgos PIT/leakage, seeds y outputs. Confirmar que test permanece `sealed_not_evaluated` salvo autorización final explícita.

## Seguridad y datos

- No versionar `.env`, secretos, Parquet completos, DuckDB, runs o checkpoints pesados.
- No hardcodear rutas personales.
- No imprimir claves API.
- Mantener adaptadores externos read-only.
- Verificar que outputs locales están ignorados.
