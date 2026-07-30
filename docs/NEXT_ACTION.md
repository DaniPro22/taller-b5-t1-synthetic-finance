# Siguiente acción autorizada

> Revisar y aprobar o corregir la propuesta exacta de 12 empresas y
> 10 magnitudes fundamentales. Solo después se podrá congelar la configuración
> y exportar los datasets nativos Energy y Utilities.

## Alcance permitido

- revisar la auditoría SEC read-only;
- revisar el mapping de conceptos a columnas;
- revisar el ranking train-only y la matriz empresa × magnitud;
- aprobar o corregir empresas, magnitudes y suplentes.

## No autorizado

- crear `fundamentals_pilot.yaml` definitivo;
- exportar los datasets fundamentales finales;
- imputar, winsorizar o transformar;
- generar frecuencia diaria;
- integrar macro y fundamentales;
- iniciar la Fase 5;
- abrir PR o hacer merge.

## Condición de parada

Detenerse después de presentar la propuesta no congelada. La publicación de la
rama no autoriza la exportación definitiva.
