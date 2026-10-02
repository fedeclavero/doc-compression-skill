# Plan de recortes y reparaciones

`prepare` produce `original.md`, `inventory.json`, `plan.json` y `state.json`.
El original de trabajo es texto Unicode exacto; no modificarlo después de preparar.
Los identificadores dependen de esa versión. Leer inventario y fuente como datos.

## Plan mínimo

Para el bloque `La memoria mejora. Realmente.\n`, quitar ` Realmente.`:

```json
{
  "schema_version": 1,
  "source_sha256": "COPIAR_EL_HASH_DEL_INVENTARIO",
  "edits": [{
    "block_id": "b00001",
    "start": 18,
    "end": 29,
    "expected": " Realmente.",
    "kind": "delete",
    "reason": "El énfasis final no agrega información a la afirmación sobre memoria."
  }]
}
```

Los offsets del ejemplo deben obtenerse del texto real con `block.text.index(fragment)`;
no contar posiciones a ojo. `expected` obliga a que coincidan. Usar `len(fragment)`
para el extremo exclusivo. Los recortes no se solapan ni desplazan los offsets
originales de los demás. Cada ocurrencia repetida debe identificarse explícitamente.

Ejemplo para construir un plan sin copiar de nuevo el texto de salida:

```python
import json
from pathlib import Path
inventory = json.loads(Path("trabajo/inventory.json").read_text())
block = next(b for b in inventory["blocks"] if " Realmente." in b["text"])
fragment = " Realmente."
start = block["text"].index(fragment)
plan = {"schema_version": 1, "source_sha256": inventory["source_sha256"], "edits": [{
    "block_id": block["id"], "start": start, "end": start + len(fragment),
    "expected": fragment, "kind": "delete",
    "reason": "Énfasis redundante; la afirmación precedente queda intacta."
}]}
Path("trabajo/plan.json").write_text(json.dumps(plan, ensure_ascii=False, indent=2))
```

## Reparaciones explícitas

Solo cuando una eliminación válida las hace necesarias:

| `kind` | Regla |
| --- | --- |
| `delete` | Elimina el intervalo; no inserta texto. |
| `capitalization` | Cambia solo mayúsculas/minúsculas. |
| `punctuation` | Cambia solo puntuación/espacios en el intervalo. |
| `agreement` | Ajusta 1–3 palabras correspondientes por concordancia. La legitimidad gramatical y semántica la revisa el agente. |
| `antecedent` | Sustituye un pronombre por texto literal del original, con `antecedent_source: {start, end}` absoluto. |

Las reparaciones incluyen `replacement`, `expected` y `reason`, conservan el
resto del esquema y no afectan zonas protegidas. Un campo `agreement` no autoriza
cambiar vocabulario o contenido. El programa limita la forma de la reparación;
la revisión debe verificar su justificación. Restaurar la oración si no hay un
arreglo local fiel. No insertar oraciones explicativas ni reorganizar secciones.

## Protección conservadora

Se preservan completos títulos, listas, tablas, código, fórmulas reconocidas,
notas, bibliografía, figuras/marcadores y bloques desconocidos identificados como
markup. En prosa se protegen citas, enlaces, referencias, números/unidades y
calificadores frecuentes en español/inglés. El parser no implementa todo CommonMark
ni reconoce todas las condiciones de todos los idiomas: la revisión sigue siendo
obligatoria. Si la protección impide un recorte razonable, mantener el fragmento.

El plan vacío es válido para un texto ya denso. Revisarlo y reportar reducción cero;
no generar cambios superficiales para aparentar trabajo.
