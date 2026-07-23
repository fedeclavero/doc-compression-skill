# Reglas por tipo de texto

Leer siempre, cualquiera sea el tipo detectado en el Paso 1.

| Tipo | Ejemplos | Foco de la compresión |
|---|---|---|
| `académico-técnico` | Manuales, taxonomías, teorías formales | Preservar definiciones y clasificaciones |
| `académico-ensayístico` | Filosofía, epistemología, argumentación | Preservar la línea argumental completa |
| `divulgación-científica` | Textos accesibles, psicología popular | Preservar conceptos + un ejemplo por concepto |
| `técnico-profesional` | Informes, manuales de software, documentación | Preservar instrucciones, specs y datos |
| `periodístico-editorial` | Opinión, columnas, crónicas | Preservar la tesis del autor y la evidencia citada |
| `narrativo-expositivo` | Ensayos literarios, memorias, relatos informativos | Preservar voz autoral y estructura narrativa |
| `mixto` | Combinación de varios | Estrategia por sección |

---

## Textos académicos

### Académico-técnico (manuales, taxonomías, teorías formales)

- Conservar **todas** las definiciones, sin excepción, con la terminología exacta del autor.
- Conservar las taxonomías y clasificaciones completas: eliminar una categoría rompe el sistema.
- Reducir los ejemplos ilustrativos a uno por concepto (el más claro) — nivel L6.
- Mantener la estructura de capítulos y secciones intacta.
- Los niveles L9 y L10 casi nunca aplican: en este tipo de texto los ejemplos suelen ser estructurales y los argumentos rara vez son secundarios.

### Académico-ensayístico (epistemología, filosofía, argumentación)

- Conservar la línea argumental completa: cada paso lógico importa, incluidos los conectores que marcan la inferencia ("por lo tanto", "sin embargo", "de ahí que"). Eliminarlos rompe la cadena aunque parezcan transiciones.
- Conservar las posiciones de los autores citados y las objeciones que el autor se plantea a sí mismo.
- Conservar las citas textuales verbatim. Se puede comprimir la prosa introductoria alrededor de una cita secundaria, pero no el texto citado.
- Preservar el hedging ("podría", "sugiere", "en cierto sentido"): en filosofía no es relleno, es precisión. **No aplicar L8 a este tipo de texto.**
- Preservar la voz y el registro del autor.

### Divulgación científica (textos accesibles, psicología popular)

- Conservar los conceptos clave y al menos un ejemplo por concepto.
- Eliminar anécdotas redundantes cuando ya hay una que ilustra el mismo punto.
- Conservar las analogías que hacen comprensible un concepto técnico: suelen ser el único puente al lector, no adorno.
- Es el tipo que más tolera compresión agresiva: la redundancia pedagógica es intencional y abundante.

---

## Textos no académicos

### Técnico-profesional (informes, manuales de software, documentación)

- Preservar instrucciones y procedimientos verbatim; nunca fusionar pasos.
- Preservar especificaciones, valores de configuración, comandos y salidas de ejemplo.
- Preservar advertencias, notas, precauciones y avisos de deprecación.
- Eliminar contexto introductorio redundante ("esta guía le mostrará cómo…") con L3.
- En informes: preservar hallazgos, cifras y recomendaciones; comprimir la metodología descriptiva.

### Periodístico-editorial (opinión, columnas, crónicas)

- Preservar la tesis/posición del autor y toda la evidencia, datos y fuentes citadas.
- Eliminar la prosa retórica y las repeticiones de la tesis (habitualmente se enuncia tres veces: entrada, desarrollo, cierre — conservar la mejor formulación y el cierre).
- Mantener el tono editorial: no neutralizar la voz del autor ni convertir opinión en informe.
- Preservar el lead: en periodismo la primera oración carga la información principal.

### Narrativo-expositivo (ensayos literarios, memorias, relatos informativos)

- Preservar la voz autoral y el tono narrativo.
- Preservar las escenas y momentos estructuralmente necesarios.
- Eliminar descripciones redundantes y pasajes que repiten el mismo mood o la misma idea.
- Mantener la estructura temporal del relato: nunca reordenar cronológicamente lo que el autor entrelazó.
- Cuidado con L4: en textos literarios la adjetivación suele ser sustantiva, no decorativa. Aplicar solo a intensificadores claramente vacíos.

---

## Mixto

1. Segmentar el documento e identificar el tipo de cada sección.
2. Aplicar la estrategia correspondiente a cada una.
3. Repartir el presupuesto de eliminación entre secciones según su tipo, no uniformemente: una sección técnica dentro de un ensayo se comprime mucho menos que la prosa que la rodea.
4. Dejar constancia en el reporte final de qué estrategia se aplicó a cada parte.
