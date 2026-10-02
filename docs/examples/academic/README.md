# Ejemplo académico v4

Fuente: [fixture original](../../../doc-compression/evals/fixtures/academico-tecnico-es.md).
Salida: [Markdown](chapter.md) · [PDF](chapter.pdf).
Trazabilidad: [plan](plan.json) · [revisión](review.json) · [auditoría](audit.json).

585 → 531 palabras: 9,23% de reducción. Se mantuvieron las tres definiciones,
ambos ejemplos positivistas, cita de Kuhn, tabla, consecuencias docentes y referencias.
Los recortes afectan preámbulos, meta-comentarios y énfasis redundantes; se conservó
“habitualmente” porque matiza el reconocimiento de los paradigmas.

El PDF tiene tres páginas. Se cotejaron caracteres recuperados —incluida la tabla—
y se inspeccionaron las tres páginas: texto completo, jerarquía y tabla legibles.
La revisión semántica fue realizada por el agente autor; no es una evaluación humana
ni una comparación independiente. El ejemplo no establece una reducción típica.

Reproducir la comprobación desde la raíz del repositorio:

```bash
python3 doc-compression/scripts/fidelity_check.py \
  doc-compression/evals/fixtures/academico-tecnico-es.md \
  docs/examples/academic/chapter.md \
  --plan docs/examples/academic/plan.json \
  --review docs/examples/academic/review.json --text
```
