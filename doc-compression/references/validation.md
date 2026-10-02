# Verificación con límites explícitos

## Tres resultados diferentes

1. **Integridad mecánica:** texto producido por el plan exacto, estructura conservada,
   bloques protegidos sin cambios, fuentes/candidatos vinculados por SHA-256.
2. **Revisión semántica:** un agente o una persona comparó el resultado con la fuente,
   identificó información necesaria y comprobó su conservación. No es una prueba formal.
3. **Entrega:** archivo completo, legible y en el formato solicitado; requiere revisar
   el renderizado además del texto intermedio.

`fidelity_check.py ORIGINAL COMPRIMIDO` sigue disponible. Su contrato v4:

| Salida | Exit | Significado |
| --- | --- | --- |
| `UNCHANGED` | 0 | Texto idéntico; no se afirma reducción. |
| `REVIEWED` | 0 | Plan anclado y registro de revisión aceptados. Requiere `--plan` y `--review`. |
| `FAIL` | 1 | Integridad o estructura inválida. |
| Error de entrada | 2 | No pudo verificarse. |
| `REVIEW_REQUIRED` | 3 | No encontró un error mecánico bloqueante, falta revisión. |

La CLI antigua nunca devuelve un `PASS` genérico para prosa cambiada. Sin plan,
las reparaciones autorizadas pueden producir `FAIL`; verificar con su plan para
preservar trazabilidad. Un objetivo de porcentaje es informativo, no calidad.

## Completar el registro de revisión

`review-template` crea todos los checks en `false`. Completar:

- `reviewer`: identidad descriptiva del agente/revisor; `review_method`:
  `agent_comparison`, `independent_agent` o `human` según lo realizado.
- `blocks`: exactamente los bloques cambiados. Cada uno: `accepted`, los cuatro
  `checks`, `source_evidence` literal de ese bloque y `rationale` específica.
- `global_checks`: cobertura, orden argumental, referencias cruzadas y comprensión.
- `comprehension_checks`: preguntas preparadas desde el original, con
  `source_evidence`, `output_evidence` y `equivalent`. Las evidencias deben existir
  literalmente en cada documento. Incluir limitaciones, excepciones y contrastes
  de las secciones modificadas, además de la tesis central.
- `limitations`: problemas reales que afectan el uso, sin claims de certeza.

Antes de aprobar cada recorte, buscar pérdida de negación, modalidad, cuantificación,
condición, causalidad, población, unidad, fecha, autor, antecedente o premisa. Comprobar
que no se construyó una afirmación nueva al juntar trozos de frases distintas.
Una semejanza léxica o una puntuación de similitud no resuelven estas preguntas.

La CLI comprueba hashes, cobertura del registro y presencia de evidencias. No puede
saber si alguien marcó checks sin leer. Nunca usar un bucle que asigne `true` a todos
los campos como sustituto de la revisión. Los fixtures automáticos solo ejercitan
el protocolo; las pruebas de comportamiento evalúan al agente.

## Recuperación

Ante pérdida: restaurar del original, aplicar un plan nuevo, revisar de nuevo.
Después de dos reparaciones locales sin resolver la duda, conservar el pasaje.
Nunca reducir protecciones o convertir errores en avisos para lograr un porcentaje.
No interpretar falta de detecciones como ausencia demostrada de pérdidas.
