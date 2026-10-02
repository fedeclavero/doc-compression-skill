# Extracción adaptativa y normalización

## Elegir capacidad sin trasladar trabajo técnico al usuario

1. Texto/Markdown: lectura UTF-8 estricta; UTF-16 con BOM en el núcleo. Para otra
   codificación, identificarla y pasar `--encoding`; nunca aceptar bytes arbitrarios
   como latin-1 silenciosamente.
2. PDF nativo: Poppler (`pdfinfo`, `pdftotext`) por página. Mantener el manifiesto.
3. PDF escaneado/mixto: extracción nativa primero; OCR solo en páginas con señales
   de extracción dudosa. Usar Tesseract instalado con idiomas correctos.
4. DOCX/EPUB/HTML/PPTX: usar una capacidad instalada que preserve estructura y activos.
   Los scripts incluidos no implementan esos lectores. Para Google Docs, preferir
   conector autorizado disponible antes de pedir exportación manual.
5. Si falta un motor, aprovechar alternativas instaladas. Instalar solo dentro de
   las autorizaciones existentes; pedir una autorización concreta cuando sea necesaria.

```bash
python3 <skill-dir>/scripts/extract_document.py --capabilities
python3 <skill-dir>/scripts/extract_document.py entrada.pdf --output extraido.txt --ocr --lang spa+eng
```

Los motores externos incluidos requieren POSIX. Texto/Markdown y el núcleo son
portables. La presencia de un ejecutable no demuestra que la conversión funcione.

## OCR ligero por página

El motor base es Tesseract, sin obligación de GPU ni descarga de un modelo de visión
gigante. Los idiomas/modelos son dependencias opcionales del entorno. Procesar una
página a la vez, con límites de raster, memoria por proceso y tiempo. No acumular
imágenes de todo el libro ni lanzar múltiples OCR en paralelo por defecto.

La resolución de partida es 300 DPI, reducida cuando el tamaño raster o el límite
de recursos lo requiere. Una imagen inclinada o un idioma incorrecto requieren
corregir el problema de entrada; más pasadas iguales no garantizan una mejora.

El script usa señales de texto vacío, caracteres extraños y escasez de contenido
para seleccionar páginas. Son señales de triage, no pruebas de calidad. Pueden
pasar por alto un OCR existente incorrecto; inspeccionar también páginas con texto
aparentemente sano. Si la heurística no seleccionó una página errónea, usar la
capacidad OCR instalada sobre esa página y registrar la sustitución.

Si un OCR estándar no recupera fórmulas, columnas complejas o una página degradada,
escalar solo ese caso a una capacidad de visión/OCR instalada y apropiada. No
instalar automáticamente un motor pesado ni prometer la misma calidad para toda
imagen. Comparar el resultado con la página; conservar el fragmento original como
imagen cuando sea útil y el formato lo permita. Un área ilegible debe quedar
identificada, nunca reconstruida por conjetura.

## Manifiesto y puerta de revisión

`OUTPUT.manifest.json` registra hashes de fuente/texto, páginas, offsets, método,
señales, incidencias y activos visuales no extraídos. `review_required` no autoriza
comprimir. Tampoco `ok` prueba fidelidad visual: los PDF necesitan inspección de
orden, tablas, fórmulas y figuras que el extractor no reconstruye.

`prepare` detecta el manifiesto compañero y bloquea incidencias pendientes o revisión
visual faltante. Tras comparar las páginas, pasar `--extraction-review REVISION.json`:

```json
{
  "manifest_sha256": "HASH_JSON_CANONICO_DEL_MANIFIESTO",
  "canonical_sha256": "HASH_DEL_TEXTO_EXTRAIDO",
  "reviewer": "agente que comparó las páginas",
  "visuals_accounted_for": true,
  "pages": [{"page": 1, "accepted": true, "evidence": "Descripción concreta de la comparación y resolución de incidencias."}]
}
```

Cubrir todas las páginas. Obtener `manifest_sha256` con
`doc_compression_core.edits.object_hash(manifest)` desde la ruta de scripts;
`canonical_sha256` ya figura en el manifiesto. Si hubo normalización, mantener el
bruto y su manifiesto, guardar un manifiesto compañero para el normalizado con el
nuevo hash y registro `normalization` de cambios y hash bruto. Revisar esa versión;
no reutilizar una aprobación del texto anterior. Resolver esas incidencias y
registrar la comparación antes de `prepare`. Si el
texto proviene de otro lector, mantener información equivalente. Para extracción
parcial, informar las páginas pendientes y no presentar la salida como completa.

## Normalización antes del conteo

Guardar texto bruto y normalizado por separado, con registro de cambios y hashes.
Comprobar contra páginas: orden de columnas, encabezados/pies, notas, saltos de
línea, ligaduras, guiones de partición. No borrar números sueltos sin saber si son
paginación, dato, llamada o fórmula. No unir automáticamente un guion ambiguo.

Mantener figuras, tablas, fórmulas y sus llamadas mediante la capacidad documental;
el extractor incluido solo produce texto de disposición, no un documento académico
reconstruido. Si esa estructura no puede recuperarse, preservar la fuente afectada
y explicar la limitación antes de entregar.

El conteo de reducción usa el texto normalizado aprobado, no encabezados repetidos
ni errores del OCR. Informar por separado la limpieza que cambió el conteo.

## Fuentes del diseño

- [Tesseract: calidad, resolución e inclinación](https://tesseract-ocr.github.io/tessdoc/ImproveQuality.html).
- [Tesseract: línea de comandos e idiomas](https://tesseract-ocr.github.io/tessdoc/Command-Line-Usage.html).
- [Modelos tessdata_fast](https://tesseract-ocr.github.io/tessdoc/Data-Files-in-tessdata_fast.html): opción ligera; no certifica exactitud del documento concreto.
