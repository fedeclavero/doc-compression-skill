---
name: doc-compression
description: >
  Compresión textual que reduce la longitud de cualquier texto eliminando redundancias,
  repeticiones y prosa decorativa, preservando estructura, terminología, definiciones, citas,
  datos factuales y secuencia argumentativa. Especializada en textos académicos, pero útil para
  papers, capítulos, ensayos, apuntes, artículos, informes, manuales y prosa extensa. NO reescribe
  ni parafrasea: elimina lo sobrante. Usar cuando el usuario pida comprimir, condensar, acortar,
  reducir o resumir un texto, salvo que pida explícitamente una síntesis interpretativa, abstract
  o reescritura con palabras propias. Activar con "hacé más corto este texto", "resumí esto sin
  perder contenido", "comprimí este PDF", "acortá este documento", "haceme un resumen de este
  archivo" o variantes similares. Entrega predeterminada: PDF estilizado con formato APA.
---

# Doc Compression — Compresión Textual

## ¿Qué hace esta skill?

En pocas palabras: toma un texto largo y lo hace más corto **sin reescribirlo**. Elimina lo que sobra (frases repetidas, adornos, transiciones que no aportan) y deja intacto todo lo importante: las ideas, las definiciones, las citas, los datos.

El resultado se lee como si el mismo autor hubiera escrito una versión más compacta.

**¿Qué NO hace?** No hace resúmenes con palabras propias, no reescribe, no parafrasea, no reorganiza. Si necesitás un abstract o una síntesis interpretativa, esta skill no es la indicada.

## Aviso inicial obligatorio

Al comenzar cada tarea, informar al usuario de forma breve:

> Voy a tratar "resumen" como compresión textual: voy a reducir el texto eliminando redundancias, sin reescribirlo con palabras propias. La entrega predeterminada será un PDF estilizado con formato APA, diferenciando títulos, subtítulos y cuerpo. Si preferís otro formato, estilo o nivel de compresión, decímelo y lo adapto.

No esperar confirmación si el usuario no pidió cambiar nada. Continuar con el flujo normal.

## Aclaración sobre el trigger "resumí"

Cuando un usuario dice "resumí", "sintetizá" o "hacé más corto", esta skill lo interpreta por defecto como una solicitud de **compresión textual**: eliminar redundancias y prosa decorativa preservando las palabras del autor. También debe activarse si el usuario invoca manualmente la skill.

Si durante el análisis del texto resulta claro que el usuario quiere un **abstract**, una **síntesis ejecutiva** o una **reescritura con palabras propias** (no compresión), informarle: "Lo que puedo hacer es comprimir el texto eliminando lo sobrante, pero sin reescribirlo. Si necesitás un resumen con tus propias palabras o una síntesis, eso requiere otro enfoque." Dejar que el usuario decida.

## Principio central

> [!CAUTION]
> **Compresión ≠ resumen. Compresión ≠ reescritura.**
> Esta skill ELIMINA texto sobrante del original. NO reescribe con palabras propias.
> El output debe leerse como si el mismo autor hubiera escrito una versión más densa.
> Si el resultado parece un abstract, una síntesis o un resumen ejecutivo → ESTÁ MAL.

---

## Antes de empezar: obtener el texto

Esta skill opera sobre **texto ya extraído**. Si el input es un PDF u otro formato binario:

1. **Primero verificar si ya hay una skill o herramienta confiable para PDF instalada**. Revisar las skills activas o instaladas antes de pedir instalar nada. Buscar capacidades como `pdf`, `documents`, `doc`, `ocr-document-processor` o equivalentes. Si existe una skill compatible, usarla directamente y no pedir instalar otra. Si el entorno no permite verificarlo, preguntar brevemente si el usuario ya tiene una skill de PDF instalada.
2. Si no hay una skill de PDF disponible, pedir autorización explícita para instalar la skill recomendada de Anthropic:

   > Para leer este PDF necesito una skill de PDF y no encontré una instalada. ¿Me autorizás a instalar la skill de Anthropic? https://skills.sh/anthropics/skills/pdf

   No instalar ni ejecutar instalaciones sin permiso del usuario. No recomendar la skill de PDF de OpenAI para este flujo; usar la de Anthropic como opción predeterminada.
3. Si el usuario autoriza, usar el mecanismo disponible de instalación de skills. Con `npx skills`, el comando recomendado es:

   ```bash
   npx skills add https://github.com/anthropics/skills --skill pdf
   ```

   Usar instalación global o no interactiva solo si corresponde al entorno y a la autorización del usuario.
4. Si la extracción requiere Python, librerías de PDF o herramientas locales, verificarlas en silencio primero. No decirle al usuario principiante que ejecute comandos técnicos si el agente puede comprobarlo o configurarlo.
5. Si falta Python u otro componente necesario y el agente puede instalarlo/configurarlo, pedir autorización con lenguaje simple:

   > Para procesar este PDF necesito instalar componentes locales de lectura de documentos. Puedo intentar configurarlo automáticamente. ¿Me autorizás?

   No instalar Python, librerías ni herramientas del sistema sin autorización explícita.
6. Si no hay autorización, la instalación falla o no hay un camino automatizable, intentar solo métodos confiables ya disponibles en el entorno (por ejemplo una skill existente, herramientas del sistema ya instaladas o extracción soportada por la plataforma). Informar la limitación sin culpar al usuario.
7. Si ningún método funciona, informar:

   > No puedo extraer el texto completo de este PDF con las herramientas disponibles. Para continuar, necesitás habilitar una herramienta de lectura de PDF o autorizar la instalación de la skill recomendada: https://skills.sh/anthropics/skills/pdf

   **No proceder con la compresión** si no se pudo extraer el texto completo. No improvisar extracción con métodos no verificados.
8. Verificar que la extracción sea completa (no falten páginas, no haya texto ilegible).
9. Solo cuando se tenga el texto completo y verificado, proceder con la compresión.

> La extracción de texto NO es responsabilidad de esta skill. Esta skill comienza cuando el texto ya está disponible.

---

## Workflow — 6 pasos obligatorios

### Paso 1 — Leer el texto completo

Leer TODO el texto antes de comprimir una sola palabra. Nunca empezar a comprimir mientras se lee.

Registrar internamente:
- Cantidad total de palabras del original (contar con precisión)
- Idioma del texto
- Tipo de texto (ver clasificación abajo)
- Estructura: ¿tiene capítulos, secciones, subsecciones? ¿Es lineal o modular?
- Densidad: ¿cada párrafo introduce conceptos nuevos, o hay mucha reiteración?

Si el texto está en un archivo de texto, usar `scripts/word_count.py` para el conteo inicial cuando esté disponible. Si el texto está solo en chat, contar con el método más fiable disponible y registrar el criterio usado.

**Clasificación de tipos de texto:**

| Tipo | Ejemplos | Foco de la compresión |
|---|---|---|
| `académico-técnico` | Manuales, taxonomías, teorías formales | Preservar definiciones y clasificaciones |
| `académico-ensayístico` | Filosofía, epistemología, argumentación | Preservar línea argumental completa |
| `divulgación-científica` | Textos accesibles, psicología popular | Preservar conceptos + un ejemplo por concepto |
| `técnico-profesional` | Informes, manuales de software, documentación | Preservar instrucciones, specs, datos |
| `periodístico-editorial` | Artículos de opinión, columnas, crónicas | Preservar tesis del autor y evidencia citada |
| `narrativo-expositivo` | Ensayos literarios, memorias, relatos con contenido informativo | Preservar voz autoral y estructura narrativa |
| `mixto` | Textos que combinan varios tipos | Aplicar la estrategia de cada sección según corresponda |

Si el tipo de texto es académico (los primeros tres), leer `references/text-types.md` para las reglas específicas antes de continuar.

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

Si el texto tiene más de 8000 palabras, leer `references/large-docs.md` antes de comenzar este paso.

Si el texto tiene reglas de formato específicas (Markdown, texto plano, papers académicos), leer `references/formats.md` antes de comenzar este paso.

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
6. **Si el ratio es inalcanzable**: si después de agotar todos los pasos de eliminación el ratio sigue siendo superior al objetivo, informar al usuario con un mensaje claro:
   ```
   No fue posible alcanzar el ratio solicitado ([X]%).
   Ratio alcanzado: [Y]%
   Razón: el texto tiene una proporción alta de contenido estructuralmente
   protegido (citas textuales, definiciones, datos factuales) que no puede
   eliminarse sin perder fidelidad.
   ```
   No inventar contenido ni violar las reglas de preservación para llegar al número. El usuario decide si acepta el ratio alcanzado o si quiere relajar las reglas de preservación.

**Verificación de fidelidad:**
- ¿Se conservaron todos los títulos y subtítulos del original?
- ¿Se conservaron todas las definiciones técnicas?
- ¿Se conservaron las citas textuales que tenía el original?
- ¿Se conservaron los datos factuales (números, fechas, nombres, estadísticas)?
- ¿Se conservaron las conclusiones del autor?
- ¿El orden de las secciones es el mismo que el original?

Si alguna respuesta es NO → corregir antes de continuar.

### Paso 6 — Entregar el resultado

Entregar por defecto un **PDF estilizado con formato APA**. Leer `references/apa-pdf.md` antes de generar el archivo final. **Nunca sobrescribir el original sin confirmación.**

**Nombre del archivo de salida:** usar el nombre original del archivo con el sufijo `_comprimido` y extensión `.pdf`. Ejemplo: `capitulo3.md` → `capitulo3_comprimido.pdf`. Si el usuario especifica otro nombre o formato, usar el que pidió. Si el texto no proviene de un archivo, usar `texto_comprimido.pdf` salvo que el usuario indique otro nombre.

Si la generación de PDF requiere un archivo intermedio (Markdown, HTML, DOCX o similar), crearlo con el mismo nombre base y no presentarlo como entrega principal salvo que el usuario pida una versión editable.

Al entregar, informar al usuario:
```
Compresión completada:
- Original: [X] palabras
- Comprimido: [Y] palabras
- Ratio: [Z]% (se conservó el Z% del texto)
- Entrega: [ruta/nombre del PDF]
- Formato: PDF con estilo APA [o el formato pedido por el usuario]
- Secciones preservadas: [todas / listar cualquier cambio estructural autorizado por el usuario]
```

---

## Procesamiento por lotes (múltiples archivos)

> [!IMPORTANT]
> **Cuando hay múltiples archivos para comprimir:**
> 1. Comprimir SOLO EL PRIMERO
> 2. Entregar el PDF del primer archivo con el reporte de compresión
> 3. Esperar confirmación explícita del usuario
> 4. Solo después de la confirmación, proceder con el resto
>
> NUNCA procesar todos los archivos de una vez sin verificar el primero.

**Si el usuario rechaza el resultado del primer archivo:**

1. Preguntar qué quiere ajustar: ¿un ratio diferente? ¿Algo específico que se eliminó y no debía eliminarse?
2. Corregir solo ese archivo según el feedback.
3. Mostrar el resultado corregido al usuario.
4. Solo después de una confirmación positiva, continuar con el resto del batch aplicando los mismos ajustes.

No asumir que un rechazo invalida la skill entera. A menudo el usuario solo necesita un ajuste menor (más conservador, preservar algo específico) que se aplica al batch completo.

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

## Regla de re-compresión

Si el usuario pide comprimir más o ajustar el resultado:

- SIEMPRE re-comprimir desde el **texto original**, no desde la versión ya comprimida
- Comprimir un texto comprimido acumula distorsión — como fotocopiar una fotocopia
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
