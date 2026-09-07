# Obtener el texto desde un archivo binario

La extracción **no es responsabilidad de esta skill**, pero sí lo es no comprimir basura. Este archivo cubre cómo conseguir el texto y cómo limpiarlo antes de medirlo.

## 1. Buscar capacidad ya instalada — primero

Antes de pedir instalar nada, revisar las skills y herramientas activas. Buscar capacidades como `pdf`, `docx`, `documents`, `doc`, `office`, `ocr-document-processor` o equivalentes. **Si existe una compatible, usarla y no pedir instalar otra.** Si el entorno no permite verificarlo, preguntar brevemente si el usuario ya tiene una skill de documentos instalada.

## 2. Pedir autorización antes de instalar

Si no hay ninguna disponible:

> Para leer este PDF necesito una skill de PDF y no encontré una instalada. ¿Me autorizás a instalar la skill de Anthropic? https://skills.sh/anthropics/skills/pdf

Con `npx skills`:

```bash
npx skills add https://github.com/anthropics/skills --skill pdf
```

**No instalar nada sin permiso explícito.** No recomendar la skill de PDF de OpenAI para este flujo.

Si falta Python, una librería o una herramienta del sistema, verificarlo en silencio primero. No mandar a un usuario principiante a ejecutar comandos que el agente puede correr. Si hace falta autorización, pedirla en lenguaje simple:

> Para procesar este archivo necesito instalar componentes locales de lectura de documentos. Puedo configurarlo automáticamente. ¿Me autorizás?

## 3. Sin autorización o sin camino automatizable

Intentar solo métodos confiables ya disponibles en el entorno. Si ninguno funciona:

> No puedo extraer el texto completo de este archivo con las herramientas disponibles. Para continuar necesitás habilitar una herramienta de lectura de documentos o autorizar la instalación de la skill recomendada: https://skills.sh/anthropics/skills/pdf

**No comprimir sin el texto completo.** No improvisar extracción con métodos no verificados.

## Por formato

| Formato | Vía preferida | Vía alternativa |
|---|---|---|
| PDF | skill `pdf` instalada | `pdftotext -layout`, `pymupdf`, `pdfplumber` |
| DOCX | skill `docx` / `office` | `pandoc -t markdown`, `python-docx` |
| EPUB | `pandoc -t markdown` | descomprimir y leer el XHTML |
| HTML | `pandoc -t markdown` | extracción de texto plano |
| PPTX | skill `pptx` / `office` | `python-pptx` |
| Google Docs | pedir export a `.docx` o `.md` | — |

Para PDF escaneado sin capa de texto hace falta OCR: usar [olmocr](https://github.com/allenai/olmocr). Avisar explícitamente que el resultado puede tener errores de reconocimiento y que la compresión los arrastrará.

## Normalización post-extracción

> [!IMPORTANT]
> La limpieza de artefactos se hace **antes** de contar palabras, y **no cuenta como compresión**.
> Reportarla aparte: "se eliminaron 340 palabras de encabezados de página repetidos".

Artefactos típicos de PDF y cómo tratarlos:

| Artefacto | Tratamiento |
|---|---|
| Palabras partidas por guion al final de línea (`cons-\ntructivismo`) | Unir. Cuidado con guiones legítimos (`teórico-práctico`): unir solo si el resultado es una palabra del idioma |
| Encabezados y pies de página repetidos en cada página | Eliminar. Se detectan porque se repiten idénticos cada N líneas |
| Números de página sueltos entre párrafos | Eliminar |
| Saltos de línea dentro de un mismo párrafo | Unir en un párrafo continuo; conservar el salto entre párrafos |
| Notas al pie insertadas en medio del cuerpo | Mover al final de la sección o del documento, en el orden en que aparecen |
| Texto en dos columnas leído en orden equivocado | Reordenar a orden de lectura. Si no se puede reconstruir con certeza, avisar y no comprimir esa sección |
| Ligaduras rotas (`ﬁ`, `ﬂ`) y comillas mal codificadas | Normalizar a caracteres estándar |
| Marcas de agua y sellos repetidos | Eliminar |

## Verificación antes de comprimir

- El texto extraído cubre todas las páginas (comparar cantidad de secciones/capítulos con el índice si lo hay)
- No hay bloques de caracteres ilegibles ni secuencias sin sentido
- Las tablas mantienen su estructura o, si se aplanaron, están marcadas como tal
- El conteo de palabras es plausible para la extensión del documento

Si algo de esto falla, avisar al usuario e indicar qué parte quedó dudosa. Mejor comprimir un documento parcial explícitamente delimitado que uno corrupto en silencio.
