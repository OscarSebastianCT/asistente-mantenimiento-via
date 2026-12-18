# Decisiones principales

## Técnicas elegidas: agente y RAG (R3)

**Agente con herramientas.** Las preguntas sobre las planillas son de contar y sumar con filtros (mes, OT, cuadrilla, km). En mi comparación de modelos (`decision de_arquitectura.md`, octubre de 2026) los modelos lite acertaron solo entre 19 % y 31 % cuando contaban ellos mismos. Por eso el modelo solo elige la herramienta y los filtros, y pandas calcula.

**RAG.** Las preguntas de "cómo se hace" se responden con texto del manual y los procedimientos. El RAG permite citar el documento y agregar otros sin cambiar el código. No sirve para contar filas de un Excel, porque solo recupera algunos fragmentos.

**Cadena.** `rag_cadena.py` tiene la cadena RAG paso a paso, que permite medir cada etapa, y también la versión con `|` (LCEL).

## Modelo: gemini-3.5-flash-lite

En octubre elegí `gemini-3.6-flash` porque el modelo tenía que contar. Ahora cuenta pandas, así que uso el lite: en esas pruebas fue más rápido (2,6 s contra 13,9 s en promedio), costó menos y no dio errores de la API. Se cambia en `.env` con `MODELO_CHAT`. La exactitud con esta versión se mide con `python -m src.evaluar`.

## chunk_size 600 y chunk_overlap 80

Las secciones de los documentos son cortas, en general de menos de 600 caracteres, así que casi todas caben completas en un chunk y no se corta una regla por la mitad. Con estos valores el corpus queda en 21 chunks. El overlap de 80 (cerca de una oración) evita perder contexto cuando una sección sí se divide.

## k = 4

Con 21 chunks, traer 4 alcanza para juntar información de más de un documento sin mandar el corpus completo al modelo, lo que gastaría más tokens. En `/consulta-manual` se puede cambiar `k` entre 1 y 8 para comparar.

## Herramientas

| Herramienta | Para qué | Requerimiento |
|---|---|---|
| `materiales_usados` | Cantidad de materiales, detalle de una OT, y cantidades separadas por estación, ramal, mes, etc. | RF-02 |
| `trabajos_realizados` | Cuántas OT hay, cuáles son, y conteo para comparar | RF-03 y RF-04 |
| `inconsistencias_planillas` | Errores entre las dos planillas | RF-06 |
| `buscar_en_documentos` | Manual y procedimientos, con su fuente | RF-07 |

Todas solo leen: ninguna modifica datos, así que no hace falta aprobación humana.

**Filtros combinables.** Las dos consultas aceptan los mismos filtros, solos o juntos: OT, mes, año, jefe de grupo, cuadrilla, ramal, estación, falla, enlace y km. Antes tenía una herramienta por tipo de pregunta, y cada cruce nuevo obligaba a programar otra. `tests/test_combinaciones.py` prueba 63 combinaciones de uno, dos y tres filtros contra una cuenta hecha aparte.

**Criterio de km:** un trabajo pertenece a un rango si su km de inicio está dentro, aunque termine fuera. Con ese criterio salen 10 trabajos entre el km 120 y el 130; si también se exigiera el km de término serían 9. Si se pregunta por un solo km ("km 125"), se buscan los trabajos cuyo tramo toca ese kilómetro.

## Memoria de la conversación

El agente recuerda las últimas 3 preguntas de cada conversación para entender "¿y en octubre?". La interfaz manda un `conversacion_id` y la API guarda los mensajes en memoria, así que se borran al reiniciar. Solo son 3 para no gastar tokens, y sirven para entender la pregunta: el dato siempre se vuelve a consultar con una herramienta.

## Seguridad: 3 capas (R5)

1. Instrucciones en el mensaje `system` y pregunta en el mensaje `human`.
2. Datos delimitados con `<contexto>` en el RAG y `<datos>` en el agente, con la regla de tratarlos como información y no como órdenes.
3. Detección de patrones antes de llamar a Gemini, y también en los chunks recuperados.

## Dos contenedores

La API y la interfaz van separadas, como en el ejemplo de clase. Así la llave de Gemini solo está en el contenedor de la API, y se puede cambiar la interfaz sin tocar el agente. El navegador habla con la interfaz y esta le pasa la pregunta a la API, por eso no hace falta configurar CORS. `depends_on` con `service_healthy` evita que la interfaz arranque antes de que la API esté lista.
