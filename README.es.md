# Doc Compression — compresión textual extractiva adaptativa

![Doc Compression — compresión textual extractiva adaptativa](assets/banner.svg)

**Acortá documentos eliminando redundancias y conservando las palabras y el orden de los pasajes retenidos.** Una skill para artículos, capítulos, informes y documentación, con selecciones rastreables al original y una revisión semántica separada.

[English](README.md) · **Español** · [Notas de discoverability](docs/discovery.md)

> **v4.0.0:** compresión adaptativa con recortes rastreables, revisión semántica separada y OCR ligero opcional. Consultá los cambios incompatibles con v3 en el [changelog](CHANGELOG.md).

## Instalación

Necesitás Node.js/npm para ejecutar Skills CLI, un agente que cargue `SKILL.md` y Python **3.10 o posterior** para los scripts del núcleo, que usan únicamente la biblioteca estándar de Python. Extracción, OCR y generación de PDF tienen requisitos de herramientas separados; el OCR es opcional.

```bash
# Inspeccionar las skills disponibles sin instalarlas
npx skills add fedeclavero/doc-compression-skill --list

# Instalar la skill indicada siguiendo las opciones de agente y alcance del CLI
npx skills add fedeclavero/doc-compression-skill --skill doc-compression
```

Para usar este checkout local, ejecutá desde la raíz del repositorio:

```bash
npx skills add . --skill doc-compression
```

El listado remoto se verificó el 2026-10-01. Consultá las [opciones oficiales del CLI](https://github.com/vercel-labs/skills). La instalación no incluye un modelo de IA ni todos los conversores de documentos.

## Probala

Adjuntá un documento o indicá su ruta local:

> Usá doc-compression para acortar capitulo.md eliminando repeticiones. Conservá definiciones, citas y matices. Revisá cada fragmento identificado e informá la reducción real, sin forzar un porcentaje.

> Comprimí informe.pdf por eliminación. Intentá primero la extracción nativa y usá OCR opcional solo donde haga falta. Entregá Markdown y PDF si hay un generador disponible; indicá las incertidumbres de extracción.

> Shorten this chapter without rewriting. Preserve quotations, factual data and qualifications; review meaning and report the actual reduction.

## Cómo funciona v4

1. **Extraer y revisar.** Primero se intenta extraer el texto nativo. Se comprueban cobertura y orden de lectura; cuando hace falta y está disponible, se utiliza OCR ligero y adaptativo.
2. **Identificar fragmentos.** Se divide el original en fragmentos rastreables para vincular las selecciones con su ubicación de origen.
3. **Elegir recortes adaptativamente.** Se evalúa la redundancia de cada fragmento dentro del argumento. Los pasajes densos pueden quedar intactos. No hay un ratio obligatorio por defecto.
4. **Validar procedencia y estructura.** Los scripts comprueban las selecciones y las restricciones estructurales que implementan, con preservación estricta de citas, tablas, código y cada aparición numérica. Los conteos describen el resultado; no fijan una cuota de eliminación.
5. **Revisar el significado.** El agente contrasta negaciones, matices, dependencias, evidencia y continuidad con el original. La revisión abarca cada bloque y la comprensión, y queda vinculada mediante hashes a los artefactos revisados. Una validación mecánica no certifica la conservación del significado.
6. **Entregar e informar.** Se entrega el texto comprimido con los conteos reales, los resultados de validación y los problemas de extracción o semántica pendientes.

Una extensión solicitada se evalúa contra el contenido. Si cumplirla exige perder significado necesario, se explica la limitación en lugar de seguir recortando silenciosamente.

## Ejemplo breve

Texto ilustrativo, no un benchmark:

**Original**

> La muestra contiene 24 observaciones. El análisis es preliminar. El análisis es preliminar. El resultado podría reflejar un error de muestreo; no establece causalidad.

**Comprimido**

> La muestra contiene 24 observaciones. El análisis es preliminar. El resultado podría reflejar un error de muestreo; no establece causalidad.

Se elimina la oración duplicada sin números y se mantienen la única aparición numérica, la incertidumbre y la negación. Borrar «no» también podría producir una selección ordenada, pero cambiaría la conclusión: por eso se separan procedencia y revisión semántica.

## Formatos y requisitos

| Material | Tratamiento |
| --- | --- |
| Markdown / texto plano | Trabajo directo sobre el texto y su estructura. |
| PDF con texto utilizable | Extracción nativa primero; revisar cobertura de páginas y orden de lectura. |
| PDF escaneado o mixto | Tesseract opcional en las páginas que lo necesiten, según herramientas e idiomas instalados. Los errores de OCR requieren revisión. |
| DOCX, EPUB, HTML, PPTX y otros | Skills/capacidades adicionales de lectura ya instaladas; estos lectores no vienen incluidos. |
| Salida | Markdown como alternativa. El generador PDF admite un subconjunto de funciones del documento; su verificación visual sigue pendiente. Otros formatos dependen de las capacidades instaladas. |

La skill reduce **la extensión del texto**, no el peso del PDF. No promete una reducción fija, un abstract parafraseado, equivalencia semántica automática ni OCR infalible. Citas, definiciones, datos, títulos y otros contenidos protegidos requieren comprobaciones estructurales y revisión contextual.

## CLI del núcleo y pruebas rápidas

Desde la raíz del repositorio:

```bash
python3 doc-compression/scripts/compress.py --help
python3 -m unittest discover -s tests -v
```

El flujo del núcleo usa `prepare`, `apply`, `review-template` y `finalize`. Ejecutá cada subcomando con `--help` para consultar sus argumentos. El agente selecciona los fragmentos de origen y completa la revisión por bloques y de comprensión; los scripts construyen y validan los artefactos. Los hashes vinculan la revisión con el contenido revisado, sin garantizar automáticamente su significado.

## Inspeccionar la skill

- [Instrucciones del flujo](doc-compression/SKILL.md)
- [Scripts de validación](doc-compression/scripts/)
- [Guía de extracción](doc-compression/references/extraction.md)
- [Guía de evaluación](doc-compression/evals/README.md)
- [Baseline, fuentes y propuesta de metadata de GitHub](docs/discovery.md)

La compatibilidad depende de que el agente siga el flujo, lea archivos y ejecute las herramientas necesarias. Un listado correcto del CLI no equivale a una prueba integral de compatibilidad.


## Ejemplo verificado

El fixture académico pasó de **585 a 531 palabras** (9,23%), sin un cupo forzado. [PDF y artefactos rastreables](docs/examples/academic/README.md) · [Alcance y límites de validación](docs/validation-v4.md). Es un ejemplo revisado, no un benchmark universal de compresión.

[Licencia MIT](LICENSE) · [Historial de cambios](CHANGELOG.md)
