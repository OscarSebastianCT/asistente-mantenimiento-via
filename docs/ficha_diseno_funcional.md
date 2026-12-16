# Ficha de Diseño Funcional

## 1. Problema de negocio
En la oficina técnica de una empresa ficticia de mantenimiento ferroviario, los digitadores y el encargado de control de materiales responden unas 10 consultas semanales (estimación) sobre materiales usados, fallas trabajadas por kilómetro y trabajos por OT, cuadrilla o jefe de grupo. Hoy filtran a mano las dos planillas que exporta la aplicación de formularios, una de trabajos y otra de materiales, y las cruzan por número de OT. Cada consulta toma unos 5 minutos (estimación), a lo que se suma el tiempo de comprobar que los datos de ambas planillas concuerden entre sí. Como la base de datos recién se está implementando, se espera que el volumen de consultas crezca. Se espera que cualquier integrante del equipo obtenga la respuesta, con las OT de donde sale, en menos de un minuto.

## 2. Requerimientos y alcance (MVP)
### Requerimientos funcionales
- RF-01: El usuario envía una pregunta de texto a un endpoint de consulta y recibe una respuesta en JSON con las OT de origen.
- RF-02: El servicio entrega el total de cada material usado, filtrado por mes, OT o cuadrilla; si se consulta una OT, incluye también su trabajo, km y falla.
- RF-03: El servicio lista las fallas trabajadas dentro de un rango de km.
- RF-04: El servicio entrega los trabajos de un jefe de grupo o cuadrilla en un mes, con su km, estación y materiales usados.
- RF-05: Si la OT, el jefe de grupo o el periodo consultado no existe en las planillas, el servicio lo indica y no entrega una cifra inventada.
- RF-06: El servicio detecta inconsistencias entre planillas: materiales con OT inexistente en trabajos, trabajos sin materiales y Km Término menor que Km Inicio.
- RF-07: El servicio responde preguntas sobre el manual y los procedimientos de los formularios (archivos .txt o .pdf) y cita el archivo de origen.
- RF-08: Una interfaz web permite hacer las consultas.
- RF-09: El servicio se conecta directamente a la aplicación de formularios con datos reales.
### Requerimientos no funcionales
- RNF-01: Rendimiento. El endpoint de consulta responde en menos de 10 segundos en al menos 9 de cada 10 consultas de prueba.
- RNF-02: Exactitud. En las 10 preguntas de tests/preguntas_prueba.json, con respuesta calculada a mano en Excel, al menos 9 totales coinciden exactamente.
- RNF-03: Seguridad. Al buscar la clave de API en el repositorio y en la imagen Docker hay 0 coincidencias; la clave solo está en .env.
- RNF-04: Operación. El servicio levanta desde cero en un contenedor, siguiendo el README, en menos de 10 minutos.
### Alcance
Imprescindible: RF-01, RF-02, RF-03, RF-04, RF-05
Deseable: RF-06, RF-07, RF-08
Fuera de alcance: RF-09 (requiere sistemas y datos reales de la empresa)

## 3. Arquitectura de la solución
Diagrama: docs/arquitectura.md
- Modelo: Gemini (gemini-3.5-flash-lite) mediante API, con la clave en el archivo .env.
- Vector store: Chroma persistido en la carpeta chroma_db/, con el manual y los procedimientos (solo para RF-07).
- Orquestación: Agente LangChain que interpreta la pregunta, llama a las Herramientas pandas sobre las Planillas Excel (trabajos y materiales) y redacta la respuesta con las OT de origen.
- Exposición: servicio FastAPI con un endpoint de consulta, e interfaz web de una página en otro contenedor.
- Empaquetado: dos imágenes Docker (API e interfaz) levantadas con compose.yml, con las planillas y el índice montados como volumen.

## 4. Criterios de aceptación
Datos de prueba: data/planillas_simuladas.xlsx (hojas "Trabajos" y "Materiales").
- CA-01 (RF-01): Al enviar {"pregunta": "¿Cuántos tirafondos se usaron en noviembre de 2026?"} por POST al endpoint /consulta, la respuesta tiene código 200 y es un JSON con los campos "respuesta", "ots" y "herramienta".
- CA-02 (RF-02): Para la pregunta de CA-01, la respuesta indica 175 tirafondos.
- CA-03 (RF-02): Ante "¿Qué materiales se usaron en la OT 4500102?", la respuesta indica 8 pernos, 2 eclisas y 2 rieles, el km 125.5 y la falla "Riel con desgaste", y "ots" es ["4500102"].
- CA-04 (RF-03): Ante "¿Qué fallas se trabajaron entre el km 120 y el km 130?", la respuesta lista 10 trabajos y "ots" contiene exactamente esas 10 OT, entre ellas 4500102 y 4500197.
- CA-05 (RF-04): Ante "¿Cuántos trabajos hizo Pablo Rojas en noviembre de 2026?", la respuesta indica 22 trabajos, nombra la estación Pampa con 5 de ellos y "ots" contiene 22 OT.
- CA-06 (RF-05): Ante "¿Qué materiales se usaron en la OT 9999999?", OT que no existe, la respuesta contiene el texto "no encontré" y "ots" va vacía, sin ningún número de cantidad.
- CA-07 (RF-05): Ante "¿Cuántos trabajos hizo Pedro Soto en noviembre de 2026?", jefe de grupo que no existe, la respuesta contiene el texto "no encontré" y "ots" va vacía.
- CA-08 (RNF-01): Al ejecutar las 10 preguntas de tests/preguntas_prueba.json contra el endpoint, al menos 9 responden en menos de 10 segundos.
- CA-09 (RNF-02): Al comparar las 10 respuestas de tests/preguntas_prueba.json con su campo "esperado", al menos 9 coinciden exactamente.
- CA-10 (RNF-03): El comando git grep -E "AIza[0-9A-Za-z_-]{30}|AQ[.][0-9A-Za-z_-]{30}" (los dos formatos de llave de Gemini) en el repositorio y la misma búsqueda dentro de las imágenes Docker devuelven 0 coincidencias.
- CA-11 (RNF-04): Siguiendo solo el README en un equipo limpio, el servicio responde a CA-01 a los 10 minutos o antes desde el inicio.

## 5. Plan de construcción por hitos
Horas disponibles: 20 h
Margen de imprevistos: 4 h
- H1 (5 h): Planillas simuladas y tres herramientas pandas (materiales, fallas por km y trabajos por responsable) que avisan cuando no hay datos. Cubre: RF-02, RF-03, RF-04, RF-05. Se comprueba con: CA-02, CA-03, CA-04, CA-05, CA-06, CA-07.
- H2 (3 h): Agente LangChain con gemini-3.5-flash-lite que elige la herramienta y responde con las OT de origen. Cubre: RF-02, RF-05, RNF-02. Se comprueba con: CA-09.
- H3 (2 h): Servicio FastAPI con el endpoint /consulta y respuesta validada con Pydantic. Cubre: RF-01, RNF-01. Se comprueba con: CA-01, CA-08.
- H4 (2 h): Servicio empaquetado en un contenedor Docker, con la clave fuera de la imagen. Cubre: RNF-03, RNF-04. Se comprueba con: CA-10, CA-11.
- H5 (4 h): Pruebas con las 10 preguntas, README y ensayo de la defensa. Cubre: RNF-01, RNF-02. Se comprueba con: CA-08, CA-09.
