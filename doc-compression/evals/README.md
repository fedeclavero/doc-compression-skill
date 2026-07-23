# Evals de doc-compression

## Estructura

- `evals.json` — 15 casos. Cada uno tiene:
  - `prompt` — lo que escribe el usuario
  - `files` — fixtures reales del repo (rutas relativas a `doc-compression/`)
  - `automated_checks` — comprobaciones deterministas que se corren con los scripts de la skill
  - `expectations` — juicio cualitativo (LLM-judge o revisión humana)
- `fixtures/` — textos reales, escritos para este repo, con redundancia deliberada.

## Fixtures

| Archivo | Palabras | Protegido | Qué ejercita |
|---|---|---|---|
| `academico-tecnico-es.md` | ~585 | ~139 | Definiciones, taxonomía, tabla, cita, referencias |
| `ensayo-citas-es.md` | ~565 | ~119 | Citas verbatim, conectores inferenciales, hedging |
| `blog-productividad-es.md` | ~485 | ~48 | Tono conversacional, pasos numerados |
| `denso-protegido-es.md` | ~460 | ~150 | Objetivo agresivo sobre prosa comprimible |
| `tecnico-en.md` | ~398 | ~157 | Inglés, código, tabla, warnings, deprecaciones |
| `texto-corto-es.md` | ~230 | — | Umbral de 400 palabras |

Los números exactos se obtienen con el script; cambian si se editan los fixtures.

## Correr las comprobaciones automáticas

Los `automated_checks` no necesitan un harness: son invocaciones de los scripts de la skill.

```bash
cd doc-compression

# Medir un fixture y su objetivo real sobre prosa comprimible
python3 scripts/word_count.py evals/fixtures/academico-tecnico-es.md --breakdown --target 70 --text

# Verificar un output producido por el agente
python3 scripts/fidelity_check.py \
  evals/fixtures/academico-tecnico-es.md \
  /ruta/al/output_comprimido.md \
  --target 70 --text
```

`fidelity_check.py` devuelve exit code **0** si no hay errores y **1** si hay al menos uno, así que se puede encadenar en CI:

```bash
for f in evals/fixtures/*.md; do
  out="outputs/$(basename "$f")"
  python3 scripts/fidelity_check.py "$f" "$out" --target 70 || echo "FAIL: $f"
done
```

## Qué verifica cada check

| Check | Severidad | Significa |
|---|---|---|
| `invented_words` | error | Hay palabras que no existen en el original: se escribió texto nuevo |
| `reordered_or_paraphrased` | error | >3% de tokens fuera de orden: parafraseo o reordenamiento |
| `minor_reordering` | aviso | <3% fuera de orden: probablemente una edición permitida |
| `heading_missing` | error | Se eliminó un título del original |
| `heading_order` | aviso | Los títulos conservados cambiaron de orden |
| `quote_altered` | error | Una cita textual fue modificada |
| `quote_missing` | aviso | Una cita desapareció entera |
| `assistant_framing` | error | Se introdujo voz de asistente ("el autor argumenta") |
| `numbers_missing` | aviso | Datos numéricos del original ausentes |
| `under_compressed` / `over_compressed` | aviso | Ratio fuera del rango de tolerancia |

## Limitaciones conocidas

- La detección de subsecuencia es golosa: si el output reordena mucho, los conteos de tokens problemáticos se inflan en cascada. Sirve como señal de "acá pasó algo", no como diff exacto.
- `breakdown` estima el contenido protegido con heurísticas de Markdown. En texto plano sin marcado subestima tablas y código.
- Los `expectations` requieren juicio: no hay grader automático incluido. Se pueden correr con un LLM-judge o revisar a mano.
