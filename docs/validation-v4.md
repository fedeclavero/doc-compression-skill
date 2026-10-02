# Validación de v4 — 2026-10-01

Este informe registra la validación previa a la publicación de v4.0.0.
Se limitó la validación a regresiones críticas, integraciones y un ejemplo académico.

## Comprobaciones realizadas

- Suite de 56 pruebas: 55 pasaron; la prueba OCR real se omitió inicialmente porque
  Tesseract no estaba en PATH. Las pruebas incluyeron extracción/rasterización real
  con Poppler y conversión PDF real con LibreOffice, además de fallos simulados.
- Se ejecutó luego **solo** la prueba OCR omitida con Tesseract 5.5.0 y datos `spa`/`eng`
  de paquetes oficiales de Ubuntu extraídos a una carpeta temporal. Pasó. No se
  instalaron paquetes del sistema ni se cambió permanentemente PATH.
- El caso OCR usa un PDF de imagen sin capa de texto: español con acentos, negación,
  números, decimales y unidades. Transcripción igual a la referencia al ignorar
  espacios; estado de extracción conservado como `review_required`.
- Los seis fixtures pasaron comprobaciones ejecutables de partición sin pérdida,
  protección sin solapamientos, identidad y títulos. No son tests de comprensión.
- Ejemplo académico completo: fuente 585 palabras, resultado 531, once ediciones
  ancladas —tres reparaciones de mayúsculas—, cinco bloques revisados y cinco
  preguntas con evidencia. Plan, salida y revisión vinculados por hashes.
- PDF del ejemplo: cotejo de caracteres y revisión visual de sus tres páginas.
  Se corrigió el salto de celdas que alteraba la lectura extraída de la tabla.
- Frontmatter validado mediante `quick_validate.py`. Comprobación de whitespace
  del diff y enlaces relativos del paquete/documentación.

## Qué cambió frente al problema auditado

La CLI v3 aprobaba pérdidas de negaciones, signos, fórmulas, código, filas y contenido
bibliográfico. La v4 bloquea alteraciones protegidas o exige revisión para el texto
modificado. No equipara procedencia textual con preservación demostrada del significado.
El núcleo aplica planes, no genera paráfrasis mediante una API externa.

## Límites

- Un registro de revisión comprueba cobertura y evidencia, pero no demuestra que el
  revisor haya juzgado correctamente. El ejemplo fue revisado por el agente autor;
  no se completó evaluación independiente ni un estudio de comprensión humana.
- El caso OCR satisfactorio es una página sintética limpia. No valida manuscritos,
  escaneos degradados, fórmulas o diseños complejos; necesitan revisión/escalamiento.
- El parser y renderizador son conservadores y soportan un subconjunto de Markdown.
  Activos visuales, lectores adicionales y maquetación avanzada requieren otras capacidades.
- Límites de memoria son por proceso; motores externos requieren POSIX. La CI se ejecuta en GitHub con cada push; este informe registra las comprobaciones locales previas.
- Find Skills se midió contra la versión publicada. Las búsquedas no demuestran el
  efecto futuro del README/metadatos locales ni garantizan presencia en consultas amplias.

Las comprobaciones y fuentes de descubrimiento están en [discovery.md](discovery.md).
Los comandos de validación se documentan en [evals](../doc-compression/evals/README.md).
