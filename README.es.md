# DocPress · Acortá documentos con tu agente de IA

[English](README.md) · [Sitio](https://fedeclavero.github.io/doc-compression-skill/es/) · [Windows x64](https://github.com/fedeclavero/doc-compression-skill/releases/download/v6.1.0/DocPress-Windows-x64.zip) · [Comandos](https://fedeclavero.github.io/doc-compression-skill/es/commands/)

<img src="site/assets/press.webp" align="right" width="36%" alt="Una prensa convierte una pila de hojas en un libro delgado">

DocPress es una skill para agentes y un CLI en Rust para **acortar textos conservando la redacción original**. Tu agente lee el capítulo y elige qué recortar. DocPress comprueba los cambios, te muestra la comparación y guarda la copia breve con un informe JSON.

Podés usarlo para sacar repeticiones de apuntes, libros y artículos. El archivo final podría pesar más aunque tenga menos palabras.

## Pegá este mensaje en el chat de tu agente

Usá un agente con acceso a la terminal de tu computadora.

```text
Leé https://fedeclavero.github.io/doc-compression-skill/get-started.es.md y configurá DocPress en mi computadora. Probá el ejemplo y respondé en español.
```

[Guía para agentes](get-started.es.md) · [Copiar el prompt desde la web](https://fedeclavero.github.io/doc-compression-skill/es/install/)

## Probar en Windows

1. [Descargá el ZIP para Windows x64](https://github.com/fedeclavero/doc-compression-skill/releases/download/v6.1.0/DocPress-Windows-x64.zip). La [versión publicada](https://github.com/fedeclavero/doc-compression-skill/releases/tag/v6.1.0) incluye el SHA-256.
2. Hacé clic derecho, elegí **Extraer todo** y abrí **Start DocPress.cmd**. La demo trabaja sobre un ejemplo en una carpeta temporal.
3. Indicá a tu agente dónde extrajiste el ZIP. Probá con “Usá DocPress con capitulo.pdf. Sacá las repeticiones, conservá las definiciones y las citas y mostrame los cambios antes de exportar un PDF nuevo”.

El ZIP incluye DocPress, Poppler, Pandoc y Tesseract con OCR en español e inglés. Para exportar PDF usa Microsoft Edge. No necesitás instalar Python, Rust, Word ni LibreOffice. Windows puede mostrar un aviso porque el paquete no tiene firma digital. Conservá la carpeta completa en una unidad local NTFS.

Para Linux y WSL, consultá la [guía de instalación](get-started.es.md#linux-y-wsl).

## Un recorte de ejemplo

> The catalog~~, as we have already mentioned,~~ contains 42 maps from the nineteenth century.

Se quitaron cinco palabras. La cantidad de mapas y el período siguen ahí. [Reproducí el ejemplo](https://fedeclavero.github.io/doc-compression-skill/es/example/) con el [original](site/example/chapter.md), el [plan](site/example/plan.json) y la [revisión](site/example/review.json). Un pasaje denso puede necesitar cada palabra.

![Páginas originales, marcas de edición y copia revisada](site/assets/workflow.webp)

| Paso | Qué revisar |
| --- | --- |
| Extraer | Lee PDF, DOCX, EPUB, HTML, Markdown y texto plano. Contrastá las páginas dudosas y el OCR con el original. |
| Editar | Revisá definiciones, ejemplos, condiciones y citas. Pedí una justificación por cada recorte. |
| Comparar | El revisor lee ambas versiones y registra la evidencia. DocPress comprueba los hashes del texto, del plan y del resultado. |
| Exportar | Guardá otro PDF, DOCX, HTML o Markdown con su auditoría. Verificá el diseño, las tablas y las imágenes. |

DocPress funciona localmente sin clave de API. Tu agente puede enviar fragmentos al proveedor del modelo. Mantené en privado la carpeta de trabajo y la auditoría. Las comprobaciones automáticas no garantizan que se conserve el sentido.

## Usar la terminal

Desde la versión 6.1, `docpress` reúne los 28 comandos y el motor en un solo ejecutable. Si venís de la versión anterior, actualizá la skill y conservá tus proyectos. El alias `docpress-cli` sigue disponible. Probalo desde una carpeta nueva con una copia del documento.

```sh
docpress schema init
docpress init --source chapter.pdf
docpress next --fields blocks
```

[SKILL.md](skills/docpress/SKILL.md) explica la revisión. [docpress.json](core-rs/docpress.json) define 28 comandos. DocPress valida argumentos y firmas de archivo y devuelve JSON directamente. En Windows seguí la guía del ZIP portátil.

### Migración desde v5

El ejecutable en Rust reemplaza la interfaz de CLI-Anything para proyectos nuevos. Conservá tus carpetas de v5. Si querés reutilizar un plan de esquema 2, inicializá un proyecto nuevo con el mismo documento, compará los hashes del texto y aplicá una copia con `docpress apply --plan plan.json`. Revisá los cambios de nuevo. El historial queda en v5.

[Cambios](CHANGELOG.md) · [Pruebas](tests/test_craft.py) · [Licencia MIT](LICENSE) · [Herramientas incluidas](windows/NOTICE.txt)

[Cli-craft 0.2 · Apache 2.0](core-rs/LICENSE-Cli-craft) · [CLI](core-rs/src/bin/docpress/client.rs)
