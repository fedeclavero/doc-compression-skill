<p align="center">
  <img src="assets/banner.svg" alt="DocPress (cli-anything-docpress) — CLI en Rust para compresión extractiva adaptativa de documentos con agentes de IA" width="100%" />
</p>

<p align="center">
  <a href="README.md">English</a> ·
  <a href="README.es.md"><strong>Español</strong></a> ·
  <a href="llms.txt">llms.txt</a> ·
  <a href="skills/cli-anything-docpress/SKILL.md">Agent SKILL.md</a> ·
  <a href="agent-harness/DOCPRESS.md">SOP de Arquitectura</a> ·
  <a href="CHANGELOG.md">Changelog</a>
</p>

<p align="center">
  <img alt="Versión 5.0.0" src="https://img.shields.io/badge/version-5.0.0-247c68?style=flat-square" />
  <img alt="Motor Rust" src="https://img.shields.io/badge/motor-Rust_docpress--core-dea584?style=flat-square" />
  <img alt="CLI-Anything" src="https://img.shields.io/badge/CLI--Anything-PEP_420-182e29?style=flat-square" />
  <img alt="Sin API keys" src="https://img.shields.io/badge/API_keys-cero-0b7a75?style=flat-square" />
  <img alt="Licencia MIT" src="https://img.shields.io/badge/licencia-MIT-49635b?style=flat-square" />
</p>

# DocPress (`cli-anything-docpress`) — Compresión Extractiva Adaptativa de Textos y Libros para Agentes de Código

**DocPress (`cli-anything-docpress`) es una CLI open-source y skill para agentes de IA construida en Rust (`docpress-core`) bajo la metodología CLI-Anything para acortar libros, PDFs académicos, apuntes y papers sin parafrasear ni perder ideas originales.** En lugar de generar resúmenes abstractivos en tercera persona (*"este libro trata de..."*), DocPress replica cómo estudia una persona: el agente de código lee cada página con contexto, resalta las ideas esenciales, elimina adjetivos decorativos y relleno, mantiene la naturalidad mediante micro-conectores y concordancia acotados, valida el significado con una revisión vinculada por SHA-256 y entrega un **PDF comprimido que conserva las fuentes, tamaños, márgenes, imágenes, tablas y cuadros del PDF original**.

> **Evoluciona y reemplaza a `doc-compression` v4.0.0.** La versión 5.0.0 reemplaza los scripts sueltos en Python por un motor compilado en Rust (`docpress-core`), una CLI con estado y REPL (`cli-anything-docpress`), extracción nativa de DOCX/EPUB, modo **Highlight-First**, micro-conectores de cohesión, glosario entre páginas y preservación fiel del estilo visual del PDF original.

---

## Por qué la compresión extractiva supera al resumen tradicional para estudiar

Cuando le pedís a un LLM común que "resuma" un libro de 100 páginas, reescribe el contenido en viñetas genéricas: pierde definiciones exactas, negaciones críticas (*"no implica causalidad"*), excepciones, cifras con unidades y el hilo argumental del autor.

DocPress aplica **compresión extractiva adaptativa**:

| Capacidad | Resumidor IA tradicional | `doc-compression` v4 (Python) | **DocPress v5 (`cli-anything-docpress`, Rust)** |
|---|---|---|---|
| **Enfoque** | Reescritura abstractiva | Borrado literal estricto | **Borrado adaptativo + Highlight-First + micro-conectores y concordancia acotados** |
| **Motor** | API externa de LLM | Scripts Python con regex | **Rust compilado (`docpress-core`) con offsets Unicode exactos** |
| **API keys** | Requiere API key externa | Cero (el agente es el cerebro) | **Cero API keys (siempre el agente que invoca la CLI es el cerebro)** |
| **Formatos de entrada** | Texto / PDF parcial | TXT, MD, PDF texto | **6 formatos: PDF (estilo + imágenes + OCR opcional), DOCX, EPUB, HTML, MD, TXT** |
| **Formatos de salida** | Markdown / chat | MD, HTML, PDF genérico | **4 formatos: PDF estilo original (por defecto), HTML, MD, DOCX** |
| **Fidelidad visual** | Ninguna | Serif genérico fijo | **`--style original` replica tipografía, tamaños, colores, márgenes, imágenes y tablas (+ `--style apa` opcional)** |
| **Modos de lectura/auditoría** | Ninguno | Solo JSON | **3 modos: `compressed`, `highlighted` (resaltado tipo estudio), `side-by-side`** |
| **Libros de 100+ páginas** | Se trunca / pierde contexto | Manual | **`chunk next` con ventana deslizante + `glossary` entre páginas + sesiones con `undo`/`redo`** |
| **Pruebas verificadas** | N/A | Unitarias | **27/27 tests OK (3 Rust unit + 24 Python/E2E/subproceso instalado)** |

---

## Principios de diseño

1. **El agente siempre es el cerebro (0 API keys):** Funciona en **Claude Code**, **Codex**, **Antigravity**, **Cursor**, **OpenCode** y cualquier agente con terminal mediante salida `--json` determinista.
2. **Cohesión natural sin parafrasear:**
   - Anclaje exacto por subcadena (`--match`) para que el agente no tenga que contar offsets a mano.
   - Modo **Highlight-First** (`edit highlight --keep ...`): el agente marca qué fragmentos conservar y Rust compila los recortes y puentes automáticamente.
   - **Micro-glue acotado (`edit glue`):** permite `connector` (1–4 palabras), `agreement` (1–3 palabras), `capitalization`, `punctuation` y `antecedent` local con un tope por bloque que impide mecánicamente el parafraseo.
3. **Protección en dos niveles:**
   - **Protección dura (inmutable):** citas textuales, referencias `(Autor, 2021)`, números con unidades (`30.5 kJ/mol`, `42%`), fórmulas, código, enlaces, títulos, tablas, figuras/imágenes, cuadros y bibliografía.
   - **Cuantificadores de cautela (`caution_spans`):** negaciones y matices lógicos (`no`, `nunca`, `sin`, `solo`, `excepto`, `siempre`, etc.) se auditan en `caution_touches` para poder podar muletillas como *"sin lugar a dudas"* con justificación explícita sin borrar nunca una restricción lógica real.
4. **Siempre adaptativo por defecto:** Sin perfiles rígidos (`light`/`dense`). Un pasaje denso puede conservarse intacto; uno verboso se comprime de forma natural. `--target` o `--max-words` solo se aplican si el usuario los pide explícitamente y nunca fuerzan pérdida de sentido.
5. **Salida PDF fiel al original por defecto:** Extrae un `style_manifest.json` del PDF/DOCX fuente y renderiza el PDF comprimido con CSS Paged Media (`@page`) mediante Chrome headless (con fallback LibreOffice) verificado programáticamente (`%PDF-`, `pdfinfo`, `pdftotext`). Si el usuario lo solicita (o se recomienda), soporta `--style apa` (APA 7ª edición) o `--style clean`.

---

## Instalación

### 1. Instalar la skill para agentes (`skills.sh`)

```bash
npx skills add fedeclavero/doc-compression-skill --skill cli-anything-docpress
```

### 2. Compilar e instalar el motor Rust (`docpress-core`)

Requiere Rust (`cargo`), `poppler-utils` (`pdfinfo`, `pdftohtml`, `pdftotext`, `pdftoppm`) y Google Chrome / Chromium o LibreOffice:

```bash
git clone https://github.com/fedeclavero/doc-compression-skill.git
cd doc-compression-skill/core-rs
cargo build --release
mkdir -p ~/.local/bin
ln -sf "$(pwd)/target/release/docpress-core" ~/.local/bin/docpress-core
```

### 3. Instalar la CLI (`cli-anything-docpress`)

```bash
cd ../agent-harness
pip install -e .
cli-anything-docpress --json project capabilities
```

---

## Flujo de uso rápido

```bash
# 1. Ingestar PDF, DOCX, EPUB, HTML, Markdown o TXT
cli-anything-docpress --json project init capitulo.pdf -o capitulo.json

# 2. Leer por bloques/páginas con contexto deslizante y glosario activo
cli-anything-docpress --json --project capitulo.json chunk next --max-words 1200 --context 1

# 3. Registrar conceptos clave para mantener continuidad en libros largos
cli-anything-docpress --json --project capitulo.json glossary add \
  --term "ATP" \
  --definition "Moneda energética celular (su hidrólisis libera 30.5 kJ/mol)" \
  --page 1

# 4. Comprimir adaptativamente (borrado + micro-conectores o Highlight-First)
cli-anything-docpress --json --project capitulo.json edit delete \
  --block b00003 \
  --match "En primer lugar, cabe señalar que, sin lugar a dudas, " \
  --reason "Fórmula introductoria ornamental sin aporte sustantivo" \
  --qualifier-justification "'sin lugar a dudas' es muletilla enfática, no negación lógica"

cli-anything-docpress --json --project capitulo.json edit glue \
  --block b00003 \
  --kind connector \
  --match "Sin embargo, a pesar de todo lo anterior," \
  --replacement "Sin embargo," \
  --reason "Micro-conector natural manteniendo contraste"

# 5. Revisar diff y validar revisión semántica vinculada por SHA-256
cli-anything-docpress --json --project capitulo.json edit diff
cli-anything-docpress --json --project capitulo.json review template -o review.json
cli-anything-docpress --json --project capitulo.json review submit review.json

# 6. Exportar PDF preservando el estilo original del documento (por defecto)
cli-anything-docpress --json --project capitulo.json export render capitulo_estudio.pdf

# Opcionales: formato APA 7ª edición o vista original resaltada para auditar recortes
cli-anything-docpress --json --project capitulo.json export render capitulo_apa.pdf --style apa
cli-anything-docpress --json --project capitulo.json export render capitulo_resaltado.pdf --mode highlighted
```

---

## Preguntas frecuentes (FAQ)

### ¿En qué se diferencia de pedirle a una IA que "resuma este PDF"?
Un resumen tradicional reescribe el texto en tercera persona y pierde matices, definiciones exactas, citas, tablas e imágenes. DocPress aplica compresión extractiva adaptativa: conserva las ideas y el orden del autor, elimina solo ruido y adornos con trazabilidad SHA-256, mantiene la cohesión natural con micro-conectores acotados y entrega un PDF con la estética del archivo original.

### ¿Necesita API keys de OpenAI, Anthropic o Gemini?
No. Usa **cero API keys**. El agente de código que invoca `cli-anything-docpress` actúa siempre como cerebro; el motor Rust `docpress-core` ejecuta la extracción, validaciones de integridad, diffs y renderizado PDF localmente.

### ¿Conserva fuentes, tamaños, imágenes, cuadros y tablas del PDF original?
Sí. Por defecto (`--style original`), extrae un `style_manifest.json` del PDF/DOCX fuente y genera el PDF final replicando página, márgenes, familias tipográficas, tamaños, colores, tablas, cuadros e imágenes en su posición original. Si necesitás otro formato, podés elegir explícitamente `--style apa` o `--style clean`.

### ¿Cómo maneja libros de más de 100 páginas?
Mediante sesiones persistentes con bloqueo atómico (`fcntl.flock`), lectura incremental (`chunk next --max-words 1200 --context 1`) con contexto anterior/siguiente y un `glossary` acumulado entre páginas para no perder términos definidos en capítulos previos.

---

## Licencia

Licencia MIT — ver [LICENSE](LICENSE). Desarrollado en Rust y siguiendo la metodología [CLI-Anything](https://github.com/HKUDS/CLI-Anything).
