import logging
from typing import Annotated

from fastapi import Depends, FastAPI
from api import errores
from api.esquemas import Consulta, ConsultaManual, Respuesta, RespuestaManual

from src import config
from src.agente import ServicioAgente, obtener_agente
from src.rag_cadena import ServicioRAG, obtener_servicio_rag

logging.basicConfig(level=logging.INFO)

app = FastAPI(
    title="API de consultas de mantenimiento de vía",
    version="1.0.0",
    description="Agente que responde sobre las planillas de trabajos y materiales, y RAG sobre el manual de formularios"
)

errores.registrar(app) #Activar los handles/manejadores para tener una misma estructura de todos los errores

@app.get("/", tags=["sistema"], summary="Bienvenida") #127.0.0.1:8000/
def bienvenida():
    return {"respuesta": "API de consultas de mantenimiento de vía. Revisa /docs para ver los endpoints."}

@app.get("/salud", tags=["sistema"], summary="Verifica que la API responda")
def salud():
    return {
        "estado": "OK",
        "modelo_chat": config.MODELO_CHAT,
        "modelo_embedding": config.MODELO_EMBEDDINGS
    }

#Las pruebas reemplazan estas dos funciones por un modelo de mentira
def obtener_servicio() -> ServicioAgente:
    return obtener_agente()

def obtener_rag() -> ServicioRAG:
    return obtener_servicio_rag()

@app.post(
    "/consulta",
    tags=["consultas"],
    summary="Pregunta al agente (planillas y documentos)",
    response_model=Respuesta #respuesta, ots, herramienta, fuentes, citas, metricas
)
def consulta(datos: Consulta, agente: Annotated[ServicioAgente, Depends(obtener_servicio)]):
    return agente.consultar(datos.pregunta, datos.conversacion_id)

@app.post(
    "/consulta-manual",
    tags=["consultas"],
    summary="Pregunta directo al manual y los procedimientos (RAG con citas)",
    response_model=RespuestaManual #respuesta, fuentes, citas, metricas
)
def consulta_manual(datos: ConsultaManual, rag: Annotated[ServicioRAG, Depends(obtener_rag)]):
    return rag.consultar(datos.pregunta, k=datos.k)
