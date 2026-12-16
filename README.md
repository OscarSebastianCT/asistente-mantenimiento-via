# Asistente de consultas de mantenimiento de vía

Servicio que responde preguntas en lenguaje natural sobre dos planillas Excel (trabajos y materiales) y sobre el manual de los formularios digitales de terreno.

**Estado:** en desarrollo. Los datos son simulados.

## El problema

En la oficina técnica, los digitadores y quien controla los materiales responden consultas filtrando y cruzando a mano dos planillas por número de orden de trabajo (OT). Cada consulta toma unos minutos y es fácil equivocarse.

## La solución

Un agente entiende la pregunta y elige qué herramienta usar:

- **Planillas:** los números los calcula pandas, no el modelo, y cada respuesta indica las OT de donde sale.
- **Documentos:** usa RAG para buscar en el manual y los procedimientos, y cita la fuente.

Si no hay datos, responde que no los encontró, sin inventar una cifra.

## Qué se puede preguntar

- ¿Qué materiales se usaron en la OT 4500102?
- ¿Cuántas OT se realizaron en la estación Conchi?
- ¿Cuántos pernos se usaron en el ramal RPAMPA en octubre de 2026?
- ¿Hay inconsistencias en las planillas?
- ¿Cómo se corrige un formulario que ya se envió?

Los filtros se pueden combinar: OT, mes, cuadrilla, jefe de grupo, ramal, estación, falla y kilómetro.

## Avance

- [x] Configuración base y conexión con Gemini
- [x] Consultas a las planillas con pandas
- [x] Documentos, indexación y cadena RAG
- [x] Agente con herramientas y memoria
- [ ] API y página web
- [ ] Docker, evaluación y documentación final

## Cómo probarlo

Necesitas Python 3.12 o superior y una llave de Gemini.

    python -m venv venv
    venv\Scripts\activate
    pip install -r requirements.txt
    copy .env.example .env

Escribe tu llave en `.env` y luego:

| Para qué | Comando |
|---|---|
| Pruebas (no gastan tokens) | `python -m pytest` |
| Indexar los documentos | `python -m src.rag_indexer` |
| Búsqueda de prueba | `python -m src.rag_indexer --buscar "formularios sin señal"` |
| Preguntar al agente | `python -m src.agente "¿Cuántos rieles se usaron?"` |

## Estructura

- `src/servicios.py`: consultas a las planillas con pandas
- `src/rag_indexer.py` y `src/rag_cadena.py`: indexación, búsqueda y cadena RAG
- `src/agente.py`: agente, herramientas y memoria
- `src/prevencion_prompt_inyection.py`: filtro de ataques
- `data/`: planillas simuladas
- `docs/`: ficha de diseño y documentos del RAG
- `tests/`: pruebas

## Origen

La base del RAG es el ejemplo de clase Brújula Viajes, adaptado a este proyecto. Desarrollado con ayuda de IA.
