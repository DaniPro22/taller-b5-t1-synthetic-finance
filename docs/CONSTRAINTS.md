# Motor común de restricciones

## Uso

```powershell
python -m synthfinance.cli validate-constraints
```

El comando no abre datos locales ni entrena modelos. Valida los registries
congelados y ejecuta fixtures deterministas. Escribe únicamente outputs
ignorados en `data/processed/constraints/`:

- `constraint_quality.json`;
- `constraint_manifest.json`;
- `projection_fixture_results.parquet`.

## Contrato de proyección

Una petición incluye valores, días civiles, constraint spec, modo, anchors,
timestamp as-of y máscaras de observación/aplicabilidad. La respuesta conserva
raw y projected, residuales, coste, IDs, tolerancia, convergencia, warnings,
lineage y modo.

La secuencia es:

1. convertir a `float64`;
2. invertir scaler y `log1p`/`asinh` cuando el input es model-ready;
3. rechazar anchors futuros en causal e incompatibilidades;
4. aplicar bounds explícitos y auditados;
5. proyectar endpoint, suma, promedio o referencia en unidades originales;
6. medir residual y coste;
7. volver al espacio model-ready solo si se solicitó.

## Bridge frente a causal

`bridge_reconstruction` puede usar el filing o release del extremo derecho y
sirve solo para reconstrucción retrospectiva. Un guard explícito impide usarlo
en downstream causal.

`causal_nowcast` acepta únicamente anchors conocidos en el timestamp as-of. No
impone totales de un periodo todavía no publicado ni conoce el siguiente
filing. Sin anchor conocido solo son válidos bounds, signo, aplicabilidad y
otras reglas estructurales sin futuro.

## Errores visibles

Una trayectoria no consecutiva en días civiles, un anchor futuro, dos anchors
distintos para el mismo periodo, un anchor fuera de bounds o una agregación con
días missing/no aplicables produce error. Los bounds aplicados quedan en
warnings y `constraint_ids`; nunca son clipping silencioso.

