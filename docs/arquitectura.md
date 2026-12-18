# Arquitectura y flujo

## Diagrama de arquitectura

```mermaid
flowchart LR
    U[Usuario<br/>digitador / control de materiales]
    G[Gemini API<br/>chat y embeddings]

    subgraph I[Contenedor interfaz - puerto 8080]
        F[Interfaz web<br/>frontend/main.py]
    end

    subgraph D[Contenedor api - puerto 8000]
        A[API FastAPI<br/>api/main.py]
        S[Filtro de seguridad<br/>prevencion_prompt_inyection.py]
        AG[Agente LangChain<br/>agente.py]
        P[Consultas pandas<br/>servicios.py]
        R[Cadena RAG<br/>rag_cadena.py]
        E[(Planillas Excel<br/>trabajos y materiales)]
        C[(Chroma<br/>volumen indice)]
        L[(logs/*.jsonl)]
    end

    U --> F --> A
    A -->|/consulta| AG
    A -->|/consulta-manual| R
    AG --> S
    R --> S
    AG --> P --> E
    AG -->|buscar_en_documentos| C
    R --> C
    AG <--> G
    R <--> G
    AG --> L
    R --> L
```

La llave de Gemini entra solo al contenedor `api` por el archivo `.env` y nunca queda dentro de la imagen. La interfaz no la conoce: solo le pasa las preguntas a la API por la red interna de Docker (`http://api:8000`).

## Cómo interactúan los archivos

Cada flecha significa "usa a". Los archivos de apoyo los usan el agente y la cadena RAG.

```mermaid
flowchart TD
    F["frontend/main.py<br/>página web"] --> M["api/main.py<br/>rutas"]
    M --> Q["api/esquemas.py<br/>valida pregunta y respuesta"]
    M --> X["api/errores.py<br/>formato de los errores"]
    M -->|/consulta| AG["src/agente.py<br/>elige la herramienta"]
    M -->|/consulta-manual| RC["src/rag_cadena.py<br/>solo documentos"]

    AG -->|3 herramientas| SV["src/servicios.py<br/>calcula con pandas"]
    AG -->|buscar_en_documentos| RI["src/rag_indexer.py<br/>indexa y abre Chroma"]
    RC --> RI
    SV --> EX[("data/<br/>planillas Excel")]
    RI --> CO[("docs/corpus/<br/>5 documentos")]

    AG --> AP
    RC --> AP
    subgraph AP[Archivos de apoyo]
        PI["prevencion_prompt_inyection.py<br/>bloquea ataques"]
        PR["prompts.py<br/>instrucciones"]
        LL["llm.py<br/>conexión con Gemini"]
        ME["metricas.py<br/>registro en logs/"]
        UT["utilidades.py<br/>citas y texto"]
    end
```

`src/config.py` no aparece en el diagrama porque casi todos lo usan: lee el `.env` y entrega la configuración.

## Flujo de una consulta

Ejemplo: "¿Cuántos tirafondos se usaron en noviembre de 2026?"

```mermaid
sequenceDiagram
    actor U as Usuario
    participant I as Interfaz
    participant A as API
    participant S as Filtro
    participant AG as Agente
    participant G as Gemini
    participant P as pandas
    participant L as Registro

    U->>I: escribe la pregunta
    I->>A: POST /consulta
    A->>A: Pydantic valida la pregunta (si falla, 422)
    A->>AG: consultar(pregunta)
    AG->>S: validar_pregunta
    alt Es un ataque
        S-->>AG: IntentoDeInyeccionError
        AG->>L: línea con estado bloqueada
        A-->>I: 400 consulta_bloqueada, sin llamar a Gemini
    else Es segura
        AG->>G: pregunta + descripción de las herramientas
        G-->>AG: usar materiales_usados(material=tirafondos, mes=11, anio=2026)
        AG->>P: consultar_materiales
        P-->>AG: 175 y sus 24 OT, entre marcas de datos
        AG->>G: resultado de la herramienta
        G-->>AG: respuesta redactada
        AG->>L: línea con latencia, tokens y costo
        A-->>I: respuesta, ots, herramienta y métricas
    end
    I-->>U: muestra la respuesta o el mensaje de error
```

Las OT de la respuesta se toman de lo que devolvió pandas, no de lo que escribió el modelo. Si la herramienta no encuentra datos, se devuelve su texto ("no encontré...") y se descarta lo que haya redactado el modelo.
