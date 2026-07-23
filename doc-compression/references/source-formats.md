# Reglas según el formato del texto fuente

## Markdown

- Preservar todos los niveles de encabezado (`#`, `##`, `###`). No aplanar la jerarquía.
- Preservar los bloques de código verbatim, incluido el identificador de lenguaje.
- Preservar el frontmatter YAML verbatim.
- Preservar todos los links. Si se comprime el texto del link, debe seguir describiendo el destino.
- Preservar tablas. Comprimir prosa dentro de celdas solo si es claramente verbosa; nunca eliminar filas ni columnas.
- Preservar notas al pie y sus definiciones (`[^1]`), emparejadas: si se elimina la referencia, eliminar también la definición, y viceversa.
- Preservar admonitions / callouts (`> [!NOTE]`, `> [!WARNING]`) con su marcador.
- No convertir prosa en viñetas ni viñetas en prosa.

## Texto plano

- Preservar saltos de párrafo.
- Preservar marcadores estructurales visibles: títulos en MAYÚSCULAS, líneas de separación, numeración de secciones.
- No introducir formato Markdown en un texto plano.
- Si el texto usa ancho fijo (columnas alineadas, arte ASCII), no reflowear esas zonas.

## Papers y libros académicos

- Preservar el abstract/resumen del autor verbatim o con compresión mínima.
- Preservar el orden de capítulos y secciones estrictamente.
- Preservar todas las citas y la sección de referencias verbatim.
- Preservar todas las leyendas de figuras y tablas verbatim.
- Preservar las citas en el texto (`(Piaget, 1970)`, `[12]`) junto a la afirmación que sostienen: si se elimina la afirmación se elimina su cita, pero nunca al revés.
- Si hay índice o tabla de contenidos, conservarlo, pero avisar que los números de página dejan de ser válidos.
- Preservar las referencias cruzadas ("ver Capítulo 3", "como muestra la Figura 2") solo si el destino sobrevive; si el destino se eliminó, eliminar también la referencia cruzada.
- Comprimir la prosa del cuerpo con la rúbrica de niveles estándar.

## Documentación técnica

- Preservar comandos, rutas, nombres de flags, valores de configuración y salidas de ejemplo verbatim.
- Preservar la numeración de los pasos de un procedimiento; nunca fusionar dos pasos en uno.
- Eliminar el contexto introductorio redundante ("esta guía le mostrará cómo…") con L3.
- Preservar advertencias de compatibilidad, notas de deprecación y breaking changes verbatim.
