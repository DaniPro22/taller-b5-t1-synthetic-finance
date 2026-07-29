# Datos

Este directorio contiene únicamente estructura, manifests y muestras pequeñas
autorizadas. Los datos reproducibles o grandes no se versionan.

- `raw/`: descargas inmutables, ignoradas por Git.
- `interim/`: resultados intermedios reproducibles, ignorados por Git.
- `processed/`: datasets model-ready reproducibles, ignorados por Git.
- `sample/`: muestras pequeñas públicas o anonimizadas.
- `manifests/`: hashes, schemas, cobertura y lineage.

Las rutas reales se configuran en el `.env` local.
