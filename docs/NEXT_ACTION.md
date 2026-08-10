# Siguiente acción autorizada

La base común está cerrada. La secuencia de trabajo del equipo es:

1. Verificar que `develop` contiene la corrección downstream final y está verde en CI.
2. Crear el tag `v0.1.0-common-base` sobre ese commit exacto.
3. Compartir el bundle privado común de train/validation y sus SHA-256.
4. Asignar `generator_a`–`generator_d` a los cuatro integrantes.
5. Crear una rama individual desde `v0.1.0-common-base`.
6. Implementar y entrenar cada generador siguiendo [TEAM_HANDOFF](TEAM_HANDOFF.md) y [EXPERIMENT_PROTOCOL](EXPERIMENT_PROTOCOL.md).
7. Integrar outputs normalizados en Fase 13 para construir los mixes comunes y ejecutar el downstream idéntico.

El test financiero continúa `sealed_not_evaluated`. No se utiliza para seleccionar arquitectura, hiperparámetros, seed, ratio real/sintético ni modelo ganador.
