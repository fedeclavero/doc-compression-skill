# Entrega del texto comprimido

## Dos modos

### Modo lectura — por defecto

Pensado para estudiar, releer y anotar. El documento comprimido debe **ocupar menos** que el original.

- Página: A4 o Carta, según el original.
- Márgenes: 2 – 2,5 cm.
- Fuente: serif legible (Times New Roman, Georgia, Charter) o sans (Inter, Source Sans), 11–12 pt.
- Interlineado: **1,15**.
- Alineación: izquierda.
- Sin sangría de primera línea; separación entre párrafos de ~6 pt.
- Números de página abajo o arriba a la derecha.
- Jerarquía de títulos claramente diferenciada por tamaño y peso.

Entregar además el `.md` fuente junto al PDF, para que el usuario pueda editarlo o re-comprimirlo.

### Modo APA 7

Solo si el usuario lo pide explícitamente, o dice "para entregar", "formato académico", "para la facultad".

- Página: Carta por defecto; A4 si el original lo usa o el usuario lo pide.
- Márgenes: 2,54 cm / 1 pulgada en los cuatro lados.
- Fuente: Times New Roman 12 pt (o equivalente académico si no está disponible).
- Interlineado: **doble** en el cuerpo; conservar espaciados especiales en tablas, código y fórmulas.
- Alineación: izquierda, sin justificar.
- Sangría: primera línea 1,27 cm, salvo títulos, listas, tablas y bloques especiales.
- Número de página arriba a la derecha.

Jerarquía APA:

| Nivel | Formato |
|---|---|
| Título principal | Centrado, negrita |
| Nivel 1 | Centrado, negrita |
| Nivel 2 | Izquierda, negrita |
| Nivel 3 | Izquierda, negrita cursiva |
| Cuerpo | Regular 12 pt, doble espacio |

> [!WARNING]
> APA usa doble espacio: el PDF resultante puede tener **más páginas que el original** aunque
> tenga 30% menos palabras. Si el usuario pidió APA y el motivo era "que quede más manejable
> para estudiar", avisarle del trade-off y ofrecer modo lectura.

## Reglas comunes a los dos modos

- Preservar la jerarquía de títulos del original. No inventar títulos ni fusionar secciones.
- Si el original no tiene jerarquía explícita, inferir solo marcadores estructurales evidentes. No crear estructura nueva para "mejorar" el documento.
- Citas textuales, tablas, fórmulas, código, advertencias y pasos numerados: verbatim.
- Lista de referencias/bibliografía: verbatim, salvo pedido explícito de normalización.
- **No agregar** portada, abstract, autor, institución, fecha ni bibliografía si no estaban en el original o el usuario no los pidió.

## Escalera de generación

Probar en orden y parar en la primera que funcione:

1. Skill de documentos/PDF instalada en el entorno
2. `pandoc` → PDF (con `--pdf-engine=weasyprint`, `xelatex` o `wkhtmltopdf`, el que esté)
3. HTML + CSS impreso a PDF (WeasyPrint, Playwright, wkhtmltopdf)
4. DOCX generado (`python-docx`) y convertido con LibreOffice (`soffice --convert-to pdf`)
5. ReportLab
6. **Fallback: entregar el `.md`** y avisar

> [!IMPORTANT]
> Nunca abortar la compresión porque no se pudo generar el PDF. El entregable es el texto
> comprimido; el PDF es el envase. Si no hay toolchain, entregar Markdown y decirlo:
>
> > No encontré ninguna herramienta de generación de PDF en este entorno, así que te dejo el
> > archivo en Markdown (`capitulo3_comprimido.md`). Si querés el PDF, puedo instalar una
> > herramienta de conversión — decime y lo configuro.

Si la generación requiere un archivo intermedio (Markdown, HTML, DOCX), crearlo con el mismo nombre base y no presentarlo como entrega principal, salvo que el usuario pida una versión editable.

## Validación antes de entregar

- El archivo existe y no está vacío.
- El texto comprimido aparece completo (última sección incluida).
- Títulos, subtítulos y cuerpo se distinguen visualmente.
- El conteo de palabras coincide con el reporte de `fidelity_check.py`.
- No se sobrescribió el original.
- Si ya existía un `_comprimido`, se usó un nombre nuevo y se aclaró cuál es cuál.
