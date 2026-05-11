# Archivos grandes (más de 8.000 palabras)

## Estrategia de división

1. Dividir el texto en los límites de encabezados (H1 o H2).
2. **Fallback sin encabezados**: si el texto no tiene encabezados (ensayos largos, narrativa continua, textos filosóficos), dividirlo en bloques de aproximadamente 1500 palabras cortando en el límite del párrafo más cercano. Nunca cortar en el medio de una oración, ni en el medio de una lista numerada o tabla.
3. Comprimir cada sección/bloque de forma independiente, aplicando el mismo ratio a cada una.
4. Verificar que las transiciones entre secciones sigan teniendo sentido.
5. Ensamblar en el orden original.
6. Hacer una pasada final para eliminar redundancias introducidas en los límites de secciones.

## Restricciones de corte

Nunca dividir en medio de:
- Un procedimiento numerado
- Una tabla
- Un bloque de código
- Una cita textual extensa
- Una lista de definiciones relacionadas
