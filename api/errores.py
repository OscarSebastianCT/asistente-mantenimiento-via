import logging

import httpx
import httpx2
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from google.genai.errors import APIError
from langchain_google_genai.embeddings import GoogleGenerativeAIError
from starlette.exceptions import HTTPException as StarletteHTTPException

from src.config import ConfiguracionError
from src.prevencion_prompt_inyection import IntentoDeInyeccionError
from src.rag_indexer import VectorStoreVacio

logger = logging.getLogger("asistente.api")

CODIGOS_HTTP = {404: "no_encontrado", 405: "metodo_no_permitido"}

def error(estado: int, codigo: str, mensaje: str, **extra) -> JSONResponse:
    return JSONResponse(status_code=estado, content={"codigo": codigo, "mensaje": mensaje, **extra})

async def error_http(request, exc: StarletteHTTPException):
    codigo = CODIGOS_HTTP.get(exc.status_code, f"http_{exc.status_code}")
    return error(exc.status_code, codigo, str(exc.detail))

async def entrada_invalida(request, exc: RequestValidationError):
    """
    422: la petición/consulta no cumple con la estructura de Pydantic
    """
    campos = []
    for e in exc.errors():
        # e["loc"] trae algo como ('body', 'pregunta') o ('path', 'pedido_id').
        # [1:] quita 'body'/'path', e isinstance(p, str) ignora números si el JSON venía roto.
        partes = [p for p in e["loc"][1:] if isinstance(p, str)]
        campos.append(
            {
                "campo": ".".join(partes) or "cuerpo",
                "problema": e["msg"],
                # NOTA DE PRIVACIDAD: No incluimos e["input"] para no devolver ni loguear datos sensibles
            }
        )
        #campos = [ {"campo": "pedido_id", "problema": "String should match pattern '^PED-\\d{4}$'"} ]
    return error(
        422,
        "entrada_invalida",
        "La peticion no cumple el formato esperado.",
        campos=campos,
    )

async def consulta_bloqueada(request, exc: IntentoDeInyeccionError):
    #400: Capa 3 detectó un posible prompt injection
    logger.warning("Consulta bloqueada por posible prompt injection")
    return error(400, "consulta_bloqueada", str(exc))

async def servicio_no_disponible(request, exc: Exception):
    #503: Service Unavailable. Falta indexar el corpus
    codigo = "indice_no_disponible" if isinstance(exc, VectorStoreVacio) else "configuracion_incompleta"
    logger.error(f"Servicio no disponible: {exc}")
    return error(503, codigo, str(exc))

async def modelo_no_disponible(request, exc: Exception):
    #503: Gemini no respondio (saturado, limite de peticiones, llave invalida o sin internet)
    logger.error(f"Falló Gemini: {exc}")
    return error(503, "modelo_no_disponible", "El modelo no pudo responder. Espera un momento y vuelve a intentar.")

async def error_interno(request, exc: Exception):
    logger.exception(f"Error interno {request.method} {request.url.path}")
    return error(500, "error_interno", "Ocurrió un error inesperado. Comunícate con soporte")

def registrar(app) -> None:
    app.add_exception_handler(StarletteHTTPException, error_http)
    app.add_exception_handler(RequestValidationError, entrada_invalida)
    app.add_exception_handler(IntentoDeInyeccionError, consulta_bloqueada)
    app.add_exception_handler(VectorStoreVacio, servicio_no_disponible)
    app.add_exception_handler(ConfiguracionError, servicio_no_disponible)
    app.add_exception_handler(GoogleGenerativeAIError, modelo_no_disponible)
    app.add_exception_handler(APIError, modelo_no_disponible)
    app.add_exception_handler(httpx.TransportError, modelo_no_disponible) #sin internet
    app.add_exception_handler(httpx2.TransportError, modelo_no_disponible)
    app.add_exception_handler(Exception, error_interno)
