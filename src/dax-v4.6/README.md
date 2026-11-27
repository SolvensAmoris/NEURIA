# DAX v4.6 · integración NEURÍA

Esta implementación es independiente de `SolvensAmoris/emantergia/src/dax_core.py` (v4.5).

- Vector clocks: `UNKNOWN` nunca se interpreta como concurrencia.
- `REL_CANDIDATE` exige intención declarada en todos los eventos y concurrencia causal por pares. Sigue siendo candidato, no prueba semántica de REL.
- OBS recurrente: ventana finita desenrollada; las ocurrencias reciben copias independientes de los eventos.
- Ciclos estructurales/INF: supernodo cerrado con dependencias externas preservadas.
- PRED: se rompe una arista interna determinista y se registra la decisión.
- Clipping: se cuentan clamps realmente aplicados, no valores cercanos al límite.

Ejecutar desde esta carpeta:

```bash
python -m unittest -v
```

`test_criptocromo.py` valida el agregado publicado de CAL-01 (8,907/10,080 = 88.36%) y la regla de clasificación. No reproduce por sí solo la simulación TypeScript original ni reconstruye las trazas crudas.
