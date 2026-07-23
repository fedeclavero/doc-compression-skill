# Documentos grandes (más de 8.000 palabras)

## Presupuesto global, no ratio uniforme

> [!CAUTION]
> **No aplicar el mismo ratio a todas las secciones.** Una introducción motivacional puede
> comprimirse al 40%; una sección de definiciones no baja del 90% sin violar la regla de
> preservación. Ratio uniforme por sección fuerza a eliminar contenido protegido.

El objetivo se administra como **presupuesto global de palabras a eliminar**, repartido según la densidad medida de cada sección:

1. Dividir el texto y contar cada bloque:
   ```bash
   python3 scripts/word_count.py bloque_01.md --breakdown --text
   ```
2. Clasificar cada bloque por densidad: `alta` (definiciones, datos, procedimientos, referencias), `media` (argumentación, análisis), `baja` (introducciones, motivación, recapitulaciones, ejemplos extendidos).
3. Repartir el presupuesto de eliminación: baja ≈ 2× la media del documento, media ≈ la media, alta ≈ 0,3× la media.
4. Ajustar hasta que la suma dé el objetivo global.

Ejemplo — 20.000 palabras, objetivo 70% (eliminar 6.000):

| Bloque | Palabras | Densidad | A eliminar |
|---|---|---|---|
| Introducción | 2.000 | baja | 900 |
| Marco teórico | 6.000 | media | 1.800 |
| Definiciones | 4.000 | alta | 400 |
| Discusión | 6.000 | media | 1.800 |
| Conclusiones | 2.000 | media | 600 |
| **Total** | **20.000** | | **5.500** |

Si la suma no llega al objetivo, subir la agresividad de los bloques de densidad baja y media antes de tocar los de densidad alta. Si aun así no alcanza, aplicar la regla de "objetivo inalcanzable" del Paso 5.

## División

1. Cortar en límites de encabezado (H1 o H2).
2. **Sin encabezados** (ensayos largos, narrativa continua, textos filosóficos): bloques de ~1.500 palabras cortando en el límite de párrafo más cercano.
3. Nunca cortar en medio de: un procedimiento numerado, una tabla, un bloque de código, una cita textual extensa, una lista de definiciones relacionadas, una oración.

## Memoria entre bloques — obligatoria

Procesar bloques de forma independiente hace **invisible la redundancia entre bloques**, que en libros y tesis es la principal fuente de repetición: el mismo concepto se reintroduce en cada capítulo.

Mantener un archivo de estado (`_estado.md` en el directorio de trabajo) y actualizarlo después de cada bloque:

```markdown
## Conceptos ya definidos
- paradigma positivista — definido en §1.2, no volver a conservar la definición completa
- zona de desarrollo próximo — definido en §3.1

## Citas ya conservadas
- Piaget (1970), "el objetivo principal…" — §1.4

## Decisiones tomadas
- Los ejemplos de aula se conservan uno por capítulo (L6 activo)
- Palabras eliminadas hasta acá: 3.420 / presupuesto 6.000
```

Al comprimir el bloque N, leer el estado primero: si una definición ya figura, su reaparición es una repetición de nivel L2 y se elimina; su primera aparición nunca.

## Documentos de más de 35.000 palabras

No entran en una sola lectura. Avisar al usuario:

> Son ~50.000 palabras, más de lo que puedo leer de una vez. Voy a procesarlo por capítulos, llevando un registro de lo ya comprimido para no perder coherencia. Te aviso al terminar cada capítulo.

- Procesar capítulo por capítulo, escribiendo cada resultado a disco al terminarlo.
- Actualizar `_estado.md` después de cada uno.
- Nunca mantener el documento entero en contexto: leer del archivo lo que haga falta.

## Ensamblado y verificación final

1. Concatenar en el orden original.
2. Pasada de límites: eliminar redundancias que aparecieron al unir bloques (una recapitulación al final del bloque N que repite la apertura del N+1).
3. Verificar que las transiciones entre secciones sigan teniendo sentido.
4. Correr la verificación **sobre el documento completo**, no bloque por bloque:
   ```bash
   python3 scripts/fidelity_check.py original.md comprimido.md --target 70 --text
   ```
   Un texto ensamblado puede dar PASS por bloque y FAIL en conjunto (títulos fuera de orden, citas duplicadas).
