## Alcance

- Workstream y propiedad:
- Issue relacionada:
- Slot, si aplica:
- Contratos comunes afectados:

## Cambios

- _Describe únicamente los cambios incluidos._

## Fuera de alcance

- _Indica qué no se ha implementado._

## Validación

```text
python -m pytest
ruff check .
ruff format --check .
pre-commit run --all-files
git diff --check
```

## Checklist

- [ ] El cambio respeta la frontera Common / Individual / Integration / Release.
- [ ] No incluye datos, secretos, outputs ni rutas personales.
- [ ] No introduce leakage ni cambia contratos comunes sin ADR y aprobación.
- [ ] `test_status` permanece `sealed_not_evaluated` salvo autorización explícita.
- [ ] Los cuatro slots neutrales permanecen independientes.
- [ ] No se asumen cinco ratios real/sintético por defecto.
- [ ] Incluye tests y documentación proporcionales.
- [ ] Los manifests, hashes, seeds y lineage aplicables están documentados.
