## Alcance

- Fase:
- Issue relacionada:
- Contrato común afectado:

## Cambios

- _Describe los cambios incluidos._

## Validación

```text
python -m ruff check src tests
python -m ruff format --check src tests
python -m pytest
```

## Checklist

- [ ] No incluye datos, secretos ni rutas personales.
- [ ] No introduce leakage ni cambia splits/contratos sin ADR.
- [ ] Incluye tests proporcionales.
- [ ] La documentación y los comandos reproducibles están actualizados.
- [ ] No implementa modelos avanzados antes del freeze.
