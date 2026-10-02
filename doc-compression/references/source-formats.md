# Estructura y formatos de origen

- **Markdown:** conservar nivel y ocurrencias de títulos, frontmatter, enlaces,
  notas emparejadas, tablas, listas, código y marcadores de figuras. El núcleo
  aplica protección conservadora; sintaxis desconocida exige revisión adicional.
- **Texto plano:** conservar párrafos y marcadores visibles, incluyendo columnas
  alineadas. No interpretar arte ASCII o fórmulas como prosa. La salida editable
  puede conservar `.txt` si fue solicitado; no añadir títulos o listas.
- **Papers/libros:** conservar definiciones, citas y atribuciones juntas. Mantener
  referencias, tablas, figuras y leyendas. No reducir el abstract del autor si su
  función requiere lectura autónoma. Si hay índice paginado, regenerarlo al
  renderizar mediante la capacidad documental; conservar el original por separado.
- **Documentación:** comandos, rutas, flags, valores, salidas, procedimientos,
  advertencias de compatibilidad y deprecaciones permanecen intactos.

Una bibliografía termina en el siguiente título de igual o mayor jerarquía; un
apéndice posterior no debe clasificarse como bibliografía. No eliminar una nota o
figura necesaria para luego “arreglar” su referencia eliminando también la llamada.

El PDF extraído con `-layout` no es Markdown semántico. Revisar y normalizar el orden
de lectura, las tablas y la jerarquía contra las páginas antes de preparar el plan.
El núcleo no reconstruye por sí solo las figuras ni el diseño del PDF original.
