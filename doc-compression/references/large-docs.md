# Documentos grandes, reanudación y lotes

Segmentar según estructura y espacio disponible de contexto; no afirmar que un
umbral fijo de palabras equivale al límite de todos los modelos.

1. Preparar una vez el original completo. El inventario mantiene IDs/offsets.
2. Leer una sección más su contexto necesario (definiciones anteriores, conclusión
   siguiente, notas y referencias). Conservar relaciones en una nota de trabajo
   identificada por el hash del original; no reducirla a “conceptos ya vistos”.
3. Escribir decisiones de recorte por bloque con los IDs globales. Fusionar los
   planes parciales manteniendo un único `source_sha256`; aplicar desde el original.
4. Guardar cada plan terminado. `apply` persiste candidato e historial por hash.
   `status --work DIRECTORIO` comprueba que fuente y candidato no fueron alterados.
5. Tras reunir las decisiones, revisar transiciones y dependencias globales.
   Toda modificación posterior invalida la revisión anterior del resultado.

No eliminar automáticamente una definición repetida entre capítulos: puede permitir
leer ese capítulo por separado. No fijar cuotas uniformes por sección. Eliminar
solo lo prescindible; no escalar hacia argumentos distintos para completar un cupo.

Si un bloque excede el contexto, leerlo por párrafos completos con solapamiento de
contexto de lectura; aplicar cada recorte una sola vez por ID y offset. Nunca dividir
citas, tablas, procedimientos o fórmulas para forzar un tamaño.

## Lotes

Procesar todos los archivos solicitados, en el orden dado o alfabético si no se
indicó. Cada archivo tiene directorio de trabajo propio. Verificar el primero
internamente y continuar sin confirmación rutinaria. Un fallo de extracción de un
archivo no bloquea los demás: entregar un resumen por archivo y señalar el pendiente.
No presentar el lote como completo si hay archivos pendientes.

## Nueva compresión

Reabrir el original de trabajo; comprobar su hash con `status`. Generar un plan y
resultado nuevos. Nunca volver a comprimir una salida perdiendo el vínculo con la
fuente. Respetar ajustes anteriores del usuario al revisar qué conservar.
