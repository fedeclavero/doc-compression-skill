# Documento final y entrega

Entregar el formato pedido. Sin especificación, usar PDF de lectura más fuente
editable para documentos extensos; para un texto corto pegado en chat, responder
con el texto y ofrecer archivo solo cuando aporte utilidad.

## Generación

```bash
python3 <skill-dir>/scripts/render_document.py resultado.md --output resultado.pdf
```

El renderizador incluido usa HTML conservador y LibreOffice local, sin descargar
recursos remotos. Tiene un subconjunto explícito de Markdown; no es un maquetador
académico universal. Consultar `--help`. Para estructuras no soportadas, figuras,
matemática, índices o un DOCX pedido, usar una capacidad documental instalada.

`--strict-format` evita presentar Markdown como sustituto de un PDF obligatorio.
Si PDF era solo el formato predeterminado y falla, entregar la fuente íntegra y
explicar la limitación. Si ya existe ese `.md`, enlazar el validado; no sobrescribirlo
ni crear copias innecesarias para cumplir un fallback. El fallo de conversión no
invalida la compresión verificada, pero sí deja pendiente el formato solicitado.

## Diseño legible

Cuerpo de 11–12 pt, interlineado cercano a 1,15, márgenes cómodos, títulos con
jerarquía visible. Mantener suficientes espacios para leer y anotar. Menos palabras
no garantiza menos páginas si cambia la maquetación; no prometerlo sin medir.

APA únicamente si se pide expresamente. “Para estudiar” o “para la facultad” no
implica APA. Para APA utilizar capacidad documental y requisitos concretos, sin
inventar portada, autor, institución o referencias. El renderizador básico no
certifica APA completo.

## Verificación del archivo

- Existe, abre y contiene todas las secciones en orden.
- Recuperar texto del render y compararlo con el contenido visible previsto.
  Conservar signos, números, unidades, citas y operadores, no solo palabras.
- Inspeccionar visualmente páginas representativas, la última y todas las que
  contienen tablas, fórmulas, figuras, notas o cortes dudosos. Corregir desbordes,
  texto cortado, fuentes faltantes y títulos huérfanos.
- Preservar activos y referencias cruzadas; regenerar índice/numeración cuando
  corresponda. El cotejo de texto no comprueba por sí solo estas relaciones.
- No anunciar verificación visual si no se realizó. Usar una salida legible
  alternativa o informar la comprobación pendiente.

## Comunicación

Un enlace al resultado, palabras antes/después o reducción real y limitaciones
materiales. En lotes, una línea por archivo con estado y enlace. Omitir detalles
internos cuando no cambian el uso del documento. `.audit.json`, planes y revisiones
quedan como trazabilidad disponible; no son formularios para el usuario.

Conservar el nombre original y añadir `_comprimido`. Ante colisión, añadir `_2`,
`_3`, etc. Un reporte técnico no debe insertarse en la prosa del autor.
