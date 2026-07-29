# Siguiente acción autorizada

> Revisar y aprobar, corregir o rechazar la ADR 0003 y la propuesta exacta de
> 15 variables macro. Solo después se podrá congelar el registry y modificar
> `configs/data/macro_mvp.yaml`.

## Alcance permitido

- revisar `docs/DECISIONS/0003-macro-scope-realignment.md`;
- revisar `docs/MACRO_SELECTION_PROPOSAL.md` y
  `docs/MACRO_VARIABLE_CANDIDATES.md`;
- aprobar, rechazar o solicitar cambios documentales;
- congelar únicamente después de aprobación humana la fuente, código,
  frecuencia, unidad, disponibilidad y agregación de las 15 variables.

## No autorizado

- implementar nuevas descargas o adapters;
- modificar `configs/data/macro_mvp.yaml`;
- iniciar la Fase 4;
- generar datos diarios;
- descargar las 15 series completas;
- integrar macro con fundamentales;
- implementar modelos generativos avanzados;
- abrir PR o hacer merge.

## Condición de parada

Detenerse después de presentar la decisión humana sobre la ADR y la propuesta
de 15 variables. No modificar configuración ni pipeline hasta recibir una
autorización posterior explícita. La publicación documental de la rama no
autoriza el merge.
