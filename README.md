# Asistente de consultas de mantenimiento de vía

Servicio que responde preguntas en lenguaje natural sobre dos planillas Excel (trabajos y materiales) y sobre el manual de los formularios digitales de terreno. Un agente de LangChain entiende la pregunta y elige una herramienta; los números los calcula pandas, no el modelo. Cada respuesta indica las órdenes de trabajo (OT) o los documentos de donde sale.

Todos los datos son simulados.

**Video demostrativo:** (https://www.youtube.com/watch?v=6XQdCumNTlY)

## Levantar con Docker (recomendado)

Necesitas Docker Desktop abierto y una llave de Gemini (https://aistudio.google.com/api-keys).

1. Clona el repositorio y entra a la carpeta:

       git clone https://github.com/OscarSebastianCT/asistente-mantenimiento-via.git
       cd asistente-mantenimiento-via

2. Crea tu `.env` y escribe tu llave en `GEMINI_API_KEY=`:

       copy .env.example .env

   (en Mac o Linux: `cp .env.example .env`. Solo en Linux, ejecuta también `mkdir -m 777 logs`)

3. Levanta el servicio:

       docker compose up --build

4. Abre http://localhost:8080 (interfaz) o http://localhost:8000/docs (documentación de la API).

Se levantan dos contenedores: `api` (puerto 8000) e `interfaz` (puerto 8080). La interfaz espera a que la API esté lista; la primera vez demora un poco más porque se indexan los documentos. Para detenerlo: `Ctrl + C` y luego `docker compose down`.

## Levantar sin Docker (Windows, PowerShell)

Necesitas Python 3.12 o superior.

    python -m venv venv
    venv\Scripts\activate
    pip install -r requirements.txt
    copy .env.example .env
    python -m src.rag_indexer
    uvicorn api.main:app --reload

En otra terminal, también con el entorno activado, levanta la interfaz y abre http://localhost:8080:

    uvicorn frontend.main:app --port 8080

Recuerda escribir tu llave en `.env` antes de indexar.

## Preguntas de ejemplo

- ¿Cuántos tirafondos se usaron en noviembre de 2026?
- ¿Qué materiales se usaron en la OT 4500102?
- ¿Qué fallas se trabajaron entre el km 120 y el km 130?
- ¿Cuántos trabajos hizo Pablo Rojas en noviembre de 2026?
- ¿Qué jefe de grupo hizo más trabajos en noviembre de 2026?
- ¿Hay inconsistencias en las planillas?
- ¿Qué pasa con los formularios llenados sin señal?

## Qué se puede preguntar

Sobre las planillas, estos filtros se pueden usar solos o combinados:

| Filtro | Ejemplo |
|---|---|
| OT | ¿Qué materiales se usaron en la OT 4500102? |
| Cuadrilla o jefe de grupo | ¿Cuántas OT hizo la Cuadrilla 2? |
| Estación | ¿Cuántas OT se realizaron en la estación Conchi? |
| Ramal | ¿Qué materiales se usaron en el ramal RPAMPA? |
| Kilómetro o rango | ¿Qué trabajos hay en el km 125? |
| Mes y año | ¿Qué materiales se usaron en octubre de 2026? |
| Tipo de falla o enlace | ¿Cuántas eclisas sueltas hubo? |
| Varios a la vez | ¿Cuántos pernos usó la Cuadrilla 1 en RPAMPA en noviembre? |
| Separado por grupo | ¿Cuántos materiales se usaron por estación? |

También se puede seguir la conversación: después de una pregunta, escribir "¿y en octubre?".

## Endpoints de la API

| Método | Ruta | Qué hace |
|---|---|---|
| GET | `/` | Bienvenida |
| GET | `/salud` | Verifica que la API responda |
| POST | `/consulta` | Pregunta al agente. Devuelve `respuesta`, `ots`, `herramienta`, `fuentes`, `citas` y `metricas` |
| POST | `/consulta-manual` | Pregunta directo al RAG. Devuelve `respuesta`, `fuentes`, `citas` y `metricas` |
| GET | `/docs` | Documentación automática |

Todos los errores usan el mismo formato: `{"codigo": "...", "mensaje": "..."}`.

## Comandos útiles

Se ejecutan con el entorno virtual activado (pasos de "Levantar sin Docker").

| Para qué | Comando |
|---|---|
| Pruebas (no gastan tokens) | `python -m pytest -v` |
| Indexar los documentos | `python -m src.rag_indexer` |
| Ver los chunks guardados | `python -m src.rag_indexer --inspeccionar` |
| Búsqueda de prueba, muestra los chunks recuperados | `python -m src.rag_indexer --buscar "formularios sin señal"` |
| Preguntar desde la terminal | `python -m src.agente "¿Cuántos rieles se usaron?"` |
| Evaluar las 10 preguntas con Gemini real (con la API levantada) | `python -m src.evaluar` |
| Evaluar preguntas con filtros combinados y memoria | `python -m src.evaluar --combinaciones` |

Para agregar documentos, copia archivos `.txt` o `.pdf` (con texto, no escaneados) en `docs/corpus/` y vuelve a indexar (con Docker: `docker compose restart api`). Solo se procesan los chunks nuevos y se borran los que ya no existen.

## Registro de consultas

Cada consulta al agente agrega una línea a `logs/registro_agente.jsonl` con fecha, pregunta, estado (`ok`, `bloqueada` o `error`), latencia por etapa, tokens de entrada y salida, y costo estimado. Las de `/consulta-manual` quedan en `logs/registro_rag.jsonl`.


## Resultados

Probado con Gemini real el 17-12-2026:

- Pruebas automáticas: **129 de 129** pasan (`python -m pytest`).
- Evaluación con las 10 preguntas de la ficha: **10 de 10 correctas**, todas en menos de 10 segundos. El detalle está en [docs/resultado_evaluacion.md](docs/resultado_evaluacion.md).
- Ejemplos de costo: una pregunta a las planillas usó unos 2.500 tokens (USD 0,0009) y una a los documentos, unos 3.200 tokens (USD 0,0011).
- Un ataque de prompt injection queda bloqueado antes de llamar al modelo, así que no gasta tokens.
- Hay un ejemplo del registro en [docs/ejemplo_registro.jsonl](docs/ejemplo_registro.jsonl).

## Estructura

- `api/`: rutas, esquemas de Pydantic y manejo de errores
- `src/agente.py`: agente y sus 4 herramientas
- `src/servicios.py`: consultas a las planillas con pandas
- `src/rag_indexer.py` y `src/rag_cadena.py`: indexación, búsqueda y cadena RAG
- `src/prompts.py`: plantillas de prompts
- `src/prevencion_prompt_inyection.py`: filtro de ataques
- `src/metricas.py`: latencia, tokens, costo y registro
- `frontend/`: interfaz web (`index.html`, `estilos.css` y `main.py`, que le pasa las preguntas a la API)
- `compose.yml`: levanta los dos contenedores
- `data/`: planillas simuladas
- `docs/`: [arquitectura y flujo](docs/arquitectura.md), [decisiones](docs/decisiones.md), [ficha de diseño](docs/ficha_diseno_funcional.md) y corpus
- `tests/`: pruebas

## Problemas frecuentes

| Qué pasa | Qué hacer |
|---|---|
| `docker compose` no conecta | Abre Docker Desktop y espera a que termine de iniciar |
| Dice que el puerto 8000 u 8080 está ocupado | Cierra lo que lo esté usando, o ejecuta `docker compose down` en la otra carpeta |
| "El modelo no pudo responder" | Revisa la llave en `.env`. Si está bien, espera un minuto: puede ser el límite de peticiones de Gemini |
| "La base vectorial está vacía" | La indexación falló, casi siempre por la llave. Corrige el `.env` y ejecuta `docker compose up --build` |
| PowerShell no deja activar el entorno | Ejecuta `Set-ExecutionPolicy -Scope Process RemoteSigned` y actívalo de nuevo |

## Limitaciones

- Los datos son simulados y el Excel se lee al iniciar: si cambia, hay que reiniciar el servicio.
- El agente recuerda las últimas 3 preguntas de la conversación. Se pierden al recargar la página o reiniciar la API.
- Sobre las planillas responde cantidades y conteos con los filtros de la tabla. No hace otros cálculos, como promedios o costos.
- El filtro de prompt injection busca patrones conocidos, no detecta todos los ataques. Por eso se usa junto con las otras dos capas.
- El registro guarda la pregunta completa. Con datos reales habría que ocultar los nombres de los trabajadores.
- La API no pide usuario ni clave: está pensada para usarse en el equipo local.

## Origen

El proyecto parte de los ejemplos de clase Brújula Viajes (RAG y API) y ProyectoIA (agente, interfaz y Docker), adaptados a este caso. Desarrollado con ayuda de IA.
