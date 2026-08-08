# Método simple compartido

`baseline_simple` combina un centro determinista con drift y ruido gaussiano
calibrados únicamente en eventos oficiales de train. Bridge interpola anchors;
causal usa solo el último anchor conocido. Los flujos se interpretan como
contribuciones o niveles diarios y se cierran exclusivamente en la capa común
de constraints cuando el aggregate está permitido.

Los cambios fundamentales se calculan primero dentro de cada ticker. Los
fallbacks sectoriales y globales combinan después esas innovaciones
intraempresa; nunca diferencian filings de compañías distintas entre sí. Una
feature sin dispersión real conserva innovación cero y emite warning.

La entrada contiene 28 canales y la salida únicamente 25. Los tres retornos de
mercado son contexto causal. El índice civil usa 365 días y stride 28; el índice
XNYS de 252 sesiones se conserva sin cambios.

Comando:

```powershell
python -m synthfinance.cli build-simple-baseline
```

Los outputs completos son locales e ignorados. Bridge y causal se almacenan por
separado y toda muestra conserva `sample_id`, seed, ticker, split, modo y hashes.
