# Siguiente acción autorizada

> Revisar y aprobar la ADR de realineación y seleccionar exactamente las 15
> variables macro globales, Energy y Utilities antes de modificar la
> configuración o el pipeline productivo.

## Alcance permitido

- revisar `docs/DECISIONS/0003-macro-scope-realignment.md`;
- revisar `docs/MACRO_VARIABLE_CANDIDATES.md`;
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
- hacer push, abrir PR o hacer merge.

## Condición de parada

Detenerse después de presentar la decisión humana sobre la ADR y la propuesta
de 15 variables. No modificar configuración ni pipeline hasta recibir una
autorización posterior explícita.
