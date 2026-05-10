---
name: doc-compression
description: >
  Compresión textual especializada para textos académicos, papers, capítulos de libros,
  ensayos y documentos universitarios. Reduce la longitud del texto eliminando redundancias,
  transiciones decorativas y repeticiones, preservando intactos la estructura, la terminología
  técnica, las definiciones, las citas textuales, los datos factuales y la secuencia
  argumentativa del autor. NO reescribe ni parafrasea: elimina lo sobrante. Usar siempre que
  el usuario pida comprimir, condensar, acortar o reducir un texto académico, un paper, un
  capítulo de libro, apuntes universitarios, o cualquier documento educativo extenso.
  También activar con "hacé más corto este texto", "resumí esto sin perder contenido",
  "comprimí este PDF", o cualquier variante que implique reducción textual preservando fidelidad.
---

# Doc Compression — Compresión Textual Académica

## Principio central

> [!CAUTION]
> **Compresión ≠ resumen. Compresión ≠ reescritura.**
> Esta skill ELIMINA texto sobrante del original. NO reescribe con palabras propias.
> El output debe leerse como si el mismo autor hubiera escrito una versión más densa.
> Si el resultado parece un abstract, una síntesis o un resumen ejecutivo → ESTÁ MAL.

---

## Antes de empezar: obtener el texto

Esta skill opera sobre **texto ya extraído**. Si el input es un PDF u otro formato binario:

1. Usar las herramientas disponibles (otras skills, pdfplumber, pypdf, o cualquier método que el agente considere apropiado) para extraer el texto completo.
2. Verificar que la extracción sea completa (no falten páginas, no haya texto ilegible).
3. Solo cuando se tenga el texto completo y verificado, proceder con la compresión.

> La extracción de texto NO es responsabilidad de esta skill. Esta skill comienza cuando el texto ya está disponible.

---

## Workflow — 6 pasos obligatorios

### Paso 1 — Leer el texto completo

Leer TODO el texto antes de comprimir una sola palabra. Nunca empezar a comprimir mientras se lee.

Registrar internamente:
- Cantidad total de palabras del original (contar con precisión)
- Idioma del texto
- Tipo de texto: `académico-técnico`, `académico-ensayístico`, `divulgación-científica`, o `mixto`
- Estructura: ¿tiene capítulos, secciones, subsecciones? ¿Es lineal o modular?
- Densidad: ¿cada párrafo introduce conceptos nuevos, o hay mucha reiteración?

### Paso 2 — Calcular el objetivo de compresión

> [!IMPORTANT]
> **Si el usuario NO especificó un ratio**, el objetivo por defecto es **conservar el 70% del texto** (eliminar ~30%).
>
> Esto significa: si el original tiene 10.000 palabras, el resultado debe tener aproximadamente 7.000 palabras.

| Instrucción del usuario | Objetivo | Qué se elimina |
|---|---|---|
| "comprimí" / "condensá" / sin indicación | ~70% del original | Redundancias, transiciones decorativas, ejemplos repetidos |
| "comprimí bastante" / "reducí mucho" | ~50% del original | Lo anterior + ejemplos secundarios, motivaciones no esenciales |
| "dejá solo lo esencial" | ~30% del original | Lo anterior + argumentos secundarios, todo excepto tesis y definiciones clave |
| Porcentaje explícito (ej: "al 60%") | Lo que pidió | Ajustar la profundidad de eliminación para alcanzar ese número |

**Cálculo obligatorio antes de empezar a escribir:**
```
palabras_original = [contar]
palabras_objetivo = palabras_original × ratio
```

### Paso 3 — Mapear la estructura del texto

Antes de eliminar nada, identificar en cada sección:

- **Ideas madre**: conceptos sin los cuales la sección no se entiende → NUNCA se eliminan
- **Ideas hija**: amplían una idea madre → se conservan si agregan comprensión nueva
- **Ejemplos estructurales**: ilustran algo que no se entiende sin ellos → se conservan, pueden acortarse
- **Ejemplos decorativos**: repiten con otras palabras algo ya explicado → se eliminan
- **Reiteraciones**: la misma idea expresada múltiples veces → conservar solo la mejor formulación
- **Transiciones narrativas**: "como mencionamos anteriormente", "en este apartado veremos" → se eliminan

### Paso 4 — Comprimir por eliminación

> [!CAUTION]
> **ELIMINAR texto del original. NO reescribir con palabras propias.**
> El texto comprimido debe usar las mismas palabras, frases y terminología del autor.
> Solo se permite reformular una oración si al eliminar palabras queda gramaticalmente incorrecta.

**Orden de eliminación** — seguir este orden y DETENERSE cuando se alcance el ratio objetivo:

1. **Repeticiones exactas**: la misma oración o frase aparece dos veces → eliminar la segunda
2. **Repeticiones cercanas**: la misma idea reformulada en el mismo párrafo o sección → eliminar la versión menos clara
3. **Transiciones redundantes**: "como mencionamos anteriormente", "para resumir lo que vimos", "en el siguiente apartado exploraremos" → eliminar
4. **Intensificadores decorativos**: "increíblemente importante", "extremadamente poderoso", "sumamente relevante" → eliminar el adverbio
5. **Meta-comentarios**: "en este documento exploraremos", "esta sección cubre", "el objetivo de este capítulo es" → eliminar
6. **Ejemplos secundarios**: cuando ya hay un ejemplo primario que ilustra el mismo concepto → eliminar el secundario
7. **Prosa motivacional o retórica**: frases que apelan a la emoción sin agregar contenido conceptual → eliminar
8. **Contexto de fondo**: información que no es necesaria para entender la sección actual → eliminar
9. **Matices menores**: calificaciones que no cambian el significado práctico → eliminar
10. **Argumentos secundarios**: SOLO si el ratio objetivo es ≤ 40%

> [!WARNING]
> **DETENERSE cuando se alcance el ratio objetivo.** No seguir eliminando "por las dudas".
> Si después del paso 4 ya estás en el 70%, no toques nada más. El objetivo no es eliminar todo lo eliminable, sino alcanzar el ratio y parar.

### Paso 5 — Verificar el resultado

**Este paso es OBLIGATORIO. No se puede saltar.**

1. **Contar palabras** del texto comprimido
2. **Calcular el ratio real**: `palabras_comprimido / palabras_original × 100`
3. **Verificar que esté en rango**: si el objetivo era 70%, aceptar resultados entre 60% y 80%
4. **Si está por debajo del rango** (comprimiste demasiado): volver al paso 4 y restaurar contenido eliminado, empezando por los últimos items de la lista de prioridades
5. **Si está por encima del rango** (comprimiste poco): volver al paso 4 y continuar eliminando siguiendo la lista de prioridades

**Verificación de fidelidad:**
- ¿Se conservaron todos los títulos y subtítulos del original?
- ¿Se conservaron todas las definiciones técnicas?
- ¿Se conservaron las citas textuales que tenía el original?
- ¿Se conservaron los datos factuales (números, fechas, nombres, estadísticas)?
- ¿Se conservaron las conclusiones del autor?
- ¿El orden de las secciones es el mismo que el original?

Si alguna respuesta es NO → corregir antes de continuar.

### Paso 6 — Entregar el resultado

Escribir el texto comprimido en un archivo nuevo. **Nunca sobrescribir el original sin confirmación.**

Al entregar, informar al usuario:
```
Compresión completada:
- Original: [X] palabras
- Comprimido: [Y] palabras
- Ratio: [Z]%
- Secciones preservadas: [todas / listar las que se fusionaron si aplica]
```

---

## Procesamiento por lotes (múltiples archivos)

> [!IMPORTANT]
> **Cuando hay múltiples archivos para comprimir:**
> 1. Comprimir SOLO EL PRIMERO
> 2. Mostrar el resultado al usuario con el reporte de compresión
> 3. Esperar confirmación explícita del usuario
> 4. Solo después de la confirmación, proceder con el resto
>
> NUNCA procesar todos los archivos de una vez sin verificar el primero.

---

## Qué SIEMPRE se preserva

Estos elementos son **intocables**. No se eliminan bajo ningún ratio de compresión:

- **Estructura de secciones**: todos los títulos y subtítulos, en su orden original
- **Tesis principal** del texto o de cada capítulo
- **Definiciones técnicas** — usar la terminología exacta del autor, nunca sustituir por sinónimos
- **Citas textuales** entre comillas del original — si el autor cita a otro autor, esa cita se preserva
- **Datos factuales**: números, estadísticas, fechas, nombres propios, porcentajes
- **Relaciones causa-efecto** entre conceptos
- **Distinciones y contrastes** que el autor establece
- **Conclusiones explícitas** del autor
- **Condiciones, excepciones y advertencias** que afectan el significado
- **Bloques de código, fórmulas, ecuaciones** — verbatim, sin tocar
- **Tablas y cuadros** — se puede comprimir la prosa dentro de las celdas, pero la estructura y todos los encabezados se preservan
- **Notas, advertencias, precauciones** — verbatim o con compresión mínima
- **Pasos numerados** en procedimientos — nunca fusionar ni reordenar

## Qué NUNCA se inventa

- Afirmaciones que no están en el original
- Ejemplos que no están en el original
- Títulos de sección que no están en el original
- Contexto o antecedentes que no están en el original
- Interpretaciones propias
- Motivaciones inferidas
- Conclusiones más allá de lo que el autor declaró

---

## Reglas por tipo de texto académico

### Académico-técnico (manuales, taxonomías, teorías formales)
- Conservar **todas** las definiciones, sin excepción
- Conservar las taxonomías y clasificaciones completas
- Reducir los ejemplos ilustrativos a uno por concepto (el más claro)
- Mantener la estructura de capítulos/secciones intacta

### Académico-ensayístico (epistemología, filosofía, argumentación)
- Conservar la línea argumental completa — cada paso lógico importa
- Conservar las posiciones de los autores citados
- Se pueden comprimir las citas secundarias (de autores que el autor del texto cita), pero nunca eliminarlas del todo
- Preservar la voz y el registro del autor

### Divulgación científica (textos accesibles, psicología popular)
- Conservar los conceptos clave y al menos un ejemplo por concepto
- Eliminar anécdotas redundantes (cuando ya hay una que ilustra el punto)
- Conservar las analogías que hacen comprensible un concepto técnico

### Mixto
- Identificar qué partes son técnicas y cuáles divulgativas
- Aplicar la estrategia correspondiente a cada una

---

## Reglas de formato

### Markdown
- Preservar todos los niveles de encabezado (`#`, `##`, `###`). No aplanar la jerarquía.
- Preservar todos los bloques de código verbatim, incluyendo el identificador de lenguaje.
- Preservar todos los links. Si se comprime el texto del link, debe seguir describiendo el destino.
- Preservar tablas. Comprimir prosa dentro de celdas solo si es claramente verbosa.
- No convertir prosa en listas de viñetas. No convertir listas en prosa.

### Texto plano
- Preservar saltos de párrafo.
- Preservar marcadores estructurales visibles (títulos en MAYÚSCULAS, líneas de separación).
- No introducir formato Markdown en un texto plano.

### Para papers y libros académicos
- Preservar el abstract/resumen del autor verbatim o con compresión mínima.
- Preservar el orden de capítulos y secciones estrictamente.
- Preservar todas las citas y la sección de referencias verbatim.
- Preservar todas las leyendas de figuras verbatim.
- Comprimir la prosa del cuerpo usando la prioridad de eliminación estándar.

---

## Archivos grandes (más de 8.000 palabras)

1. Dividir el texto en los límites de encabezados (H1 o H2)
2. Comprimir cada sección de forma independiente, aplicando el mismo ratio a cada una
3. Verificar que las transiciones entre secciones sigan teniendo sentido
4. Ensamblar en el orden original
5. Hacer una pasada final para eliminar redundancias introducidas en los límites de secciones

Nunca dividir en medio de un procedimiento numerado, una tabla, o un bloque de código.

---

## Regla de re-compresión

Si el usuario pide comprimir más o ajustar el resultado:

- SIEMPRE re-comprimir desde el **texto original**, no desde la versión ya comprimida
- Comprimir un texto comprimido acumula distorsión
- Si el original ya no está disponible, informar al usuario y pedir que lo provea

---

## Idioma

- El output se escribe en el mismo idioma que el input, salvo que el usuario indique lo contrario
- No traducir terminología técnica
- Si el texto mezcla idiomas (ej: español con citas en inglés), preservar cada idioma en su contexto

---

## Estilo

Igualar el registro del texto fuente:

- **Técnico**: preservar precisión, usar terminología exacta, no simplificar jerga
- **Académico**: preservar estructura argumentativa, lenguaje de hedging ("podría", "sugiere"), estilo de citación
- **Literario**: preservar tono y voz autoral
- **Conversacional**: preservar fluidez natural, eliminar relleno en vez de reestructurar

**Evitar framing de asistente en el output:**
- ❌ "El documento explica que…"
- ❌ "Esta sección cubre…"
- ❌ "El autor argumenta…"
- ❌ "En resumen…"
- ✅ Prosa comprimida que suena como el autor original

---

## Ejemplo concreto de compresión correcta vs incorrecta

### Texto original (fragmento):
> La educación, entendida como un proceso integral y permanente, constituye sin lugar a dudas uno de los pilares fundamentales y absolutamente esenciales sobre los que se construye y se sostiene una sociedad democrática, justa y equitativa. Como ya hemos mencionado anteriormente en secciones previas de este mismo documento, la educación no se limita exclusivamente a la transmisión de conocimientos formales dentro del aula, sino que abarca, de manera extraordinariamente amplia, todas las dimensiones del desarrollo humano. Piaget (1970) sostuvo que "el objetivo principal de la educación es crear personas capaces de hacer cosas nuevas y no simplemente repetir lo que otras generaciones hicieron". Este concepto, formulado hace más de cinco décadas, sigue teniendo una vigencia increíblemente poderosa en los debates educativos actuales y contemporáneos.

### ❌ INCORRECTO — esto es un abstract/reescritura:
> La educación es un pilar de la sociedad democrática. Según Piaget, su objetivo es formar personas creativas. Esta idea sigue vigente.

*Problemas: reescribió con palabras propias, eliminó la cita textual, perdió toda la complejidad.*

### ✅ CORRECTO — esto es compresión por eliminación:
> La educación, entendida como un proceso integral y permanente, constituye uno de los pilares sobre los que se construye una sociedad democrática, justa y equitativa. La educación no se limita a la transmisión de conocimientos formales dentro del aula, sino que abarca todas las dimensiones del desarrollo humano. Piaget (1970) sostuvo que "el objetivo principal de la educación es crear personas capaces de hacer cosas nuevas y no simplemente repetir lo que otras generaciones hicieron". Este concepto sigue teniendo vigencia en los debates educativos actuales.

*Qué se eliminó: "sin lugar a dudas", "absolutamente esenciales", "y se sostiene", "como ya hemos mencionado anteriormente en secciones previas de este mismo documento", "exclusivamente", "de manera extraordinariamente amplia", "formulado hace más de cinco décadas", "increíblemente poderosa", "y contemporáneos". Se preservó: la definición, la cita textual de Piaget, la estructura argumentativa, la terminología.*

---

## Estándar de calidad

Una compresión exitosa satisface este test:

> Un lector que lea la versión comprimida debe entender sustancialmente el mismo documento, en el mismo orden, con las mismas prioridades conceptuales — pero con menos palabras.

Para textos académicos, agregar: todas las definiciones siguen presentes, todas las citas textuales están intactas, todos los datos factuales se conservan, y la secuencia argumentativa del autor es rastreable de principio a fin.

---

## Lo que NO se debe hacer

- No reordenar secciones por importancia o frecuencia
- No fusionar secciones que eran separadas
- No agregar títulos que no estaban en el original
- No reemplazar la terminología del autor por sinónimos preferidos
- No convertir un texto en prosa a un outline de viñetas
- No agregar comentarios, evaluaciones o interpretaciones
- No tocar contenido dentro de bloques de código o fórmulas
- No eliminar advertencias, notas de depreciación o cambios importantes
- No comprimir un texto ya comprimido
- No producir un abstract cuando se pidió compresión
- No procesar múltiples archivos sin verificar el primero
