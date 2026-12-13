# Changelog

## 6.1.0

- One standalone Rust executable for all 28 commands on Windows, Linux and WSL. The CLI embeds a contract generated with Cli-craft 0.2 and calls the editing engine directly.
- `docpress schema`, typed flags, JSON stdin, dry runs, field selection and verified exports work without a separate client. `docpress-cli` remains a compatibility alias.
- Upgrade the skill alongside the executable. Existing DocPress 6 workspaces, `setup` and `manifest` remain supported.

Formato basado en [Keep a Changelog](https://keepachangelog.com/es-ES/1.1.0/).

## Sin publicar

- En Linux y WSL, Cli-craft 0.2.0 genera el cliente independiente `docpress-cli` con 28 comandos. Las pruebas recorren el flujo de edición, revisión y exportación con ese cliente. El ZIP de Windows 6.0.0 mantiene su instalación portátil.

## [6.0.0] — 2026-12-11

- DocPress usa Cli-craft y un ejecutable nativo con 28 comandos definidos en un manifiesto común.
- ZIP portátil para Windows x64 con demo, extracción PDF, OCR en español e inglés y exportación DOCX. La exportación PDF usa Edge.
- La revisión comprueba el porcentaje solicitado. Un encabezado aislado ya no impide avanzar al siguiente bloque.
- El formato de proyecto cambia. Conservá los proyectos de v5 y consultá la [guía de migración](README.es.md#migración-desde-v5).
- Guías para agentes, ejemplo reproducible y referencia bilingüe en GitHub Pages.


## [5.0.0] — 2026-12-09

Evolución mayor: `doc-compression` pasa a ser **DocPress (`cli-anything-docpress`)**, una CLI completa estilo CLI-Anything respaldada por un motor compilado en **Rust (`docpress-core`)**, con preservación del estilo visual original en PDF, micro-conectores de cohesión natural y soporte multi-formato.

### Cambios incompatibles

- La skill `doc-compression` (scripts Python sueltos) es reemplazada por la skill canónica `skills/cli-anything-docpress/SKILL.md` y el paquete CLI-Anything `cli-anything-docpress` (PEP 420 `cli_anything.docpress`).
- El motor de extracción, parseo, aplicación de ediciones, validación de revisión y renderizado pasa al binario nativo Rust `docpress-core` (`core-rs/`).
- El formato de salida predeterminado pasa a ser **PDF preservando el estilo original del documento fuente** (`--style original`), con `--style apa` y `--style clean` como opciones explícitas.

### Añadido

- **Motor Rust `docpress-core` (`core-rs/`):**
  - Extracción multi-formato: **PDF** (vía `pdfinfo` + `pdftohtml -xml` con inferencia de `StyleManifest`: tamaño de página, márgenes, tipografías, tamaños, colores, limpieza de encabezados/pies repetidos y extracción de imágenes a `assets/` + `--ocr` opcional), **DOCX** y **EPUB** nativos en Rust (ZIP + `quick-xml`), **HTML**, **MD** y **TXT**.
  - Anclaje exacto por subcadena (`--match` + `--occurrence`) resuelto a offsets escalares Unicode en Rust.
  - Modo **Highlight-First** (`edit highlight --keep ... --bridge ...`) que compila fragmentos resaltados en planes de recorte canónicos.
  - **Micro-glue de cohesión acotado** (`connector` 1–4 palabras, `agreement` 1–3 palabras, `capitalization`, `punctuation`, `antecedent`) con presupuesto por bloque anti-paráfrasis.
  - Protección en dos niveles: `hard_protected_spans` (inmutables) y `caution_spans` (negaciones/cuantificadores auditados en `caution_touches` con `--qualifier-justification`).
  - Lectura incremental para libros largos (`chunk next`, `chunk read --page`) con ventana de contexto y cruce automático con el glosario de conceptos (`glossary`).
  - Renderizado PDF por defecto vía CSS Paged Media (`@page`) + Google Chrome headless (con fallback LibreOffice) y verificación programática (`%PDF-`, `pdfinfo`, `pdftotext`); modos `compressed`, `highlighted` y `side-by-side`; formatos `pdf`, `html`, `md` y `docx`.
- **Harness CLI-Anything (`agent-harness/`):**
  - Click CLI con `--json`, REPL interactivo por defecto (`ReplSkin`), sesiones atómicas bloqueadas (`fcntl.flock`), auto-save en one-shot + `--dry-run`, `session undo`/`redo`/`history` y productor `preview-bundle/v1` (`preview recipes|capture|diff|latest`).
  - Suite completa de pruebas (3 tests unitarios en Rust + 24 tests Python/E2E/subproceso con `CLI_ANYTHING_FORCE_INSTALLED=1`), plan y resultados en `TEST.md`.
- **SEO & GEO del repositorio:** `README.md` y `README.es.md` optimizados (answer-first, tabla comparativa, métricas verificadas, FAQ), `llms.txt`, banner SVG actualizado y workflow CI en GitHub Actions para Rust + Python.

## [4.0.0] — 2026-10-01

Actualización mayor: compresión extractiva adaptativa, edición por fragmentos
anclados y revisión semántica separada de las comprobaciones mecánicas.

### Cambios incompatibles

- Sin objetivo predeterminado de conservar el 70%; la reducción depende del contenido.
- `fidelity_check.py` devuelve `REVIEW_REQUIRED` (exit 3) para prosa cambiada sin
  revisión vinculada. `REVIEWED` requiere plan y revisión; se retira el `PASS` genérico.
- JSON de conteo/protección renovado; imposibilidad aritmética y viabilidad semántica
  quedan separadas. Eliminado el fallback silencioso a cp1252/latin-1; codificación explícita.
- Núcleo: Python 3.10+. Herramientas externas incluidas requieren POSIX.

### Añadido

- `compress.py`: preparación, aplicación de planes, revisión, entrega y estado reanudable.
- Bloques y offsets exactos, protección estructural conservadora, reparaciones explícitas
  y artefactos/revisiones vinculados por SHA-256.
- Revisión por bloque y preguntas de comprensión con evidencia en fuente y salida.
- Extracción PDF nativa por página, OCR Tesseract opcional/adaptativo con límites;
  manifiesto de procedencia y puerta de revisión de extracción/activos visuales.
- Renderizador conservador HTML/PDF con LibreOffice y cotejo de caracteres recuperados;
  fallback Markdown para un formato no obligatorio. Tablas compactas sin salto de celda.
- Regresiones ejecutables, fixtures medidos, pruebas de integración y workflow CI.
- README bilingüe, banner SVG, metadata de interfaz y baseline de búsqueda con Find Skills.
- Ejemplo académico completo con plan, revisión, auditoría y PDF revisado visualmente.

### Corregido

- Protecciones contabilizadas como unión de intervalos, sin sumar solapamientos.
- Jerarquía/ocurrencias de títulos, límites de bibliografía, citas cortas/multilínea,
  signos y unidades, tablas, código y fórmulas reconocidas.
- Contradicciones sobre conservación, porcentajes, pasadas, textos cortos y lotes:
  controles internos y continuidad autónoma dentro del pedido del usuario.
- Eliminación del OCR pesado obligatorio, instalación ligada a un proveedor y APA
  inferido automáticamente de pedidos para estudiar o para la facultad.

### Límites documentados

- Semántica y comprensión se evalúan por un revisor; no se prueban automáticamente.
- Lectores DOCX/EPUB/HTML/PPTX, reconstrucción de figuras y maquetación avanzada dependen
  de capacidades instaladas. El parser/renderizador no implementan todo Markdown.
- La actualización del índice de Skills es externa a este repositorio; no se garantiza aparición inmediata en búsquedas.

## [3.0.0] — 2026-07-22

Revisión completa. El cambio de fondo: los pasos cuantitativos de la skill dejan de depender de estimaciones del modelo y pasan a apoyarse en scripts verificables.

### Añadido

- **`scripts/fidelity_check.py`** — verifica mecánicamente la promesa central de la skill: que el output sea un subconjunto ordenado del original. Detecta palabras inventadas, parafraseo/reordenamiento, citas alteradas o ausentes, títulos eliminados, datos numéricos perdidos y frases de framing de asistente. Exit code 0/1, usable en CI.
- **`references/extraction.md`** — obtención de texto desde PDF, DOCX, EPUB, HTML, PPTX y Google Docs, más normalización de artefactos de extracción (guiones de corte de línea, encabezados repetidos, números de página sueltos, notas al pie intercaladas, orden de columnas). La limpieza se hace antes de contar y se reporta aparte del ratio.
- Cálculo del objetivo **sobre prosa comprimible**: `word_count.py --breakdown` estima el contenido protegido (código, tablas, citas, referencias, títulos, URLs) y traduce el objetivo global al objetivo real sobre lo que sí se puede eliminar. Avisa antes de comprimir cuando el objetivo es agresivo o imposible.
- Regla de **desambiguación de porcentajes**: "al 60%" (conservar 60) vs. "un 60%" (eliminar 60). Ante duda, se declara el supuesto antes de comprimir.
- **Umbrales de tamaño**: <400 palabras avisa que la ganancia es marginal; >35.000 avisa que se procesa por capítulos con archivo de estado.
- Memoria entre bloques obligatoria (`_estado.md`) en documentos grandes, para detectar redundancia entre capítulos.
- Escalera de fallback para generación de PDF; si no hay toolchain se entrega Markdown en vez de abortar.
- Regla anti prompt-injection: el documento es material de trabajo, nunca instrucciones.
- Reglas para qué mostrar en el chat según el tamaño del output, y para colisión de nombres de archivo.
- `evals/fixtures/` con 6 textos reales y `evals/README.md` con instrucciones de ejecución.
- 9 evals nuevos, incluidos casos adversariales: contenido protegido con ratio agresivo, umbral de texto corto, inglés con código y tablas, desambiguación de porcentaje, entorno sin toolchain de PDF, sobre-compresión, re-compresión, lote e inyección en el documento.
- `CHANGELOG.md`; `license` y `metadata.version` en el frontmatter.

### Cambiado

- **Entrega por defecto: modo lectura** (interlineado 1,15, jerarquía de títulos, `.md` fuente al lado) en vez de APA. APA 7 sigue soportado a pedido, con aviso del trade-off: al usar doble espacio, el PDF puede tener más páginas que el original aunque tenga 30% menos palabras.
- El "orden de eliminación" de 10 pasadas globales se reemplaza por una **rúbrica de 10 niveles con agresividad preasignada** en el Paso 2 y aplicada en una sola pasada. La versión anterior describía un algoritmo iterativo con medición intermedia que no era ejecutable.
- **Tolerancia generalizada**: ±5 puntos porcentuales o ±10% relativo, el que sea mayor. Antes solo estaba definida para el objetivo del 70% (±10 puntos), lo que en el tramo del 30% permitía resultados entre 20% y 40%.
- Los niveles se habilitan según el objetivo **sobre prosa comprimible**, no sobre el total. Esto corrige que el tramo del 50% fuera aritméticamente inalcanzable: los argumentos secundarios solo se habilitaban a ≤40% global.
- El aviso inicial ahora es **condicional y en el idioma del usuario**: solo dice lo que el usuario no especificó, y no se repite. Antes era un texto fijo en español que se emitía aunque el usuario ya hubiera pedido otro formato.
- `references/text-types.md` **se lee siempre**. Antes solo se leía para los tres tipos académicos, dejando inalcanzables las reglas de los otros cuatro tipos que la skill dice soportar.
- `references/large-docs.md`: presupuesto global repartido por densidad de sección en vez de ratio uniforme por sección, que forzaba a eliminar definiciones para cumplir el número.
- Los pasos 1 y 5 exigen correr los scripts. Prohibido estimar conteos a ojo.
- La `description` del frontmatter ahora incluye triggers en inglés.
- `references/formats.md` → `references/source-formats.md`; `references/apa-pdf.md` → `references/delivery.md`.
- SKILL.md consolidado: la regla "no reescribir" pasa de 8 repeticiones a 2, liberando espacio para las reglas que sí necesitan atención.

### Corregido

- **Regla de restauración invertida.** La v2 obligaba a restaurar contenido eliminado cuando el ratio quedaba por debajo del rango, es decir, a reinyectar relleno para llegar a un número. Ahora la regla es asimétrica: si `fidelity_check` da PASS y no se tocó contenido protegido, el resultado se reporta y se ofrece restaurar; nunca se rellena por defecto.
- **La excepción gramatical** ("se permite reformular si queda agramatical") era ilimitada y habilitaba parafraseo arbitrario. Reemplazada por una lista cerrada de seis ediciones permitidas.
- `word_count.py`: crasheaba con traceback en archivos latin-1/cp1252 (típicos de exportaciones de Word) y en archivos inexistentes; devolvía `ratio_percent: 0` con un original vacío; contaba código, URLs y frontmatter dentro del denominador del ratio. Ahora: cadena de encodings con fallback, errores legibles con exit code 2, error explícito con original vacío, soporte de stdin (`-`), flags `--breakdown`, `--target` y `--text`.
- Las listas de referencias y bibliografía faltaban en la lista canónica de "qué siempre se preserva" de SKILL.md, aunque el README y la referencia de entrega decían que se preservan.
- Leyendas de figuras y tablas agregadas a la misma lista.
- `evals.json`: los 6 casos apuntaban a rutas Windows (`c:\docs\…`) con `"files": []`, es decir, fixtures inexistentes. Ningún eval era ejecutable.
- README: el árbol de archivos omitía `scripts/` y `references/apa-pdf.md`; la entrega PDF/APA por defecto —la feature principal de la v2.1— no estaba documentada; el comando `/install https://skills.sh/...` no existe; la lista de compatibilidad afirmaba soporte en entornos que no cargan el estándar Agent Skills.
- `.gitignore` no ignoraba artefactos de Python pese a haber scripts en el repo.

## [2.1.0] — 2026

- Entrega predeterminada en PDF con formato APA.
- Verificación de skills de PDF instaladas antes de proponer una instalación.

## [2.0.0] — 2026

- Reescritura mayor con 14 mejoras: workflow de 6 pasos, clasificación por tipos de texto, procesamiento por lotes, referencias de formato y documentos grandes, evals iniciales.

## [1.0.0] — 2026

- Versión inicial: compresión académica por eliminación.
