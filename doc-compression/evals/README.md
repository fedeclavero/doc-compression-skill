# Evaluación v4

Desde la raíz del repositorio:

```bash
python3 -m unittest discover -s tests -v
python3 doc-compression/evals/run_evals.py
```

La primera orden ejecuta regresiones y pruebas de integridad, planes, revisión,
estado, límites de extracción, renderizado y fallbacks. La segunda comprueba los
seis fixtures declarados en `evals.json`; no ejecuta ni puntúa comprensión semántica.
Ambas devuelven código no cero al fallar. La CI ejecuta el núcleo en Python 3.10 y
3.14; las integraciones reales se omiten cuando el motor requerido no está instalado.

## Capas de evidencia

- **Regresiones deterministas:** los ejemplos de negación, signos, fórmulas, citas,
  tablas y jerarquía de v3 no pueden volver a una aprobación mecánica engañosa.
- **Integración:** se generan PDFs sintéticos temporalmente; no dependen de rutas
  personales. Capacidades ausentes y timeouts se simulan explícitamente mediante
  mocks. Las pruebas con motores reales están identificadas y condicionadas a su
  presencia. Un mock no es una medición de reconocimiento OCR.
- **Comportamiento del agente:** los casos `agent_evaluations` requieren ejecutar
  la skill y revisar sus artefactos; no son comandos disfrazados de assertions.
  Guardar plan, fuente, salida, revisión y reporte en un directorio separado.
- **Comprensión:** preparar preguntas desde el original sobre conceptos, límites,
  distinciones y relaciones. Evaluar si ambas versiones permiten responderlas;
  revisión humana o independiente complementa el juicio del agente autor.

No hay objetivo universal de porcentaje, tamaño mínimo de texto ni popularidad
como sustituto de calidad. Informar reducción, pérdidas encontradas, completitud
de entrega e intervenciones necesarias. No extrapolar un caso satisfactorio a
una garantía universal ni presentar validaciones de fixtures como benchmarks de IA.

Los conteos se calculan en cada ejecución, no se duplican en tablas estáticas.
La evaluación documentada de esta actualización está en `docs/validation-v4.md`
en la raíz del repositorio.
