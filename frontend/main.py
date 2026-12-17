#Interfaz web: entrega la pagina y le pasa las preguntas a la API
import os
from pathlib import Path

import httpx
from fastapi import FastAPI, Request
from fastapi.responses import FileResponse, JSONResponse

#En Docker la API se llama "api" (nombre del servicio en compose.yml). Sin Docker es localhost
API_URL = os.getenv("API_URL", "http://localhost:8000")
CARPETA = Path(__file__).resolve().parent

app = FastAPI(title="Interfaz de consultas")

@app.get("/")
def inicio():
    return FileResponse(CARPETA / "index.html")

@app.get("/estilos.css")
def estilos():
    return FileResponse(CARPETA / "estilos.css")

@app.get("/salud")
def salud():
    return {"estado": "OK", "api": API_URL}

@app.post("/preguntar")
async def preguntar(request: Request):
    #paso la pregunta tal como llega, la API es la que valida
    try:
        async with httpx.AsyncClient(timeout=60) as cliente: #el agente llama a Gemini mas de una vez
            r = await cliente.post(f"{API_URL}/consulta", content=await request.body(), headers={"Content-Type": "application/json"})
        return JSONResponse(r.json(), status_code=r.status_code)
    except httpx.TimeoutException:
        return JSONResponse({"codigo": "tiempo_agotado", "mensaje": "La consulta demoró demasiado. Vuelve a intentar."}, status_code=504)
    except (httpx.TransportError, ValueError): #no conecta, o responde algo que no es JSON
        return JSONResponse({"codigo": "api_no_disponible", "mensaje": "No se pudo contactar a la API."}, status_code=502)
