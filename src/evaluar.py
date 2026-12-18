#Evalua el endpoint /consulta con Gemini real usando tests/preguntas_prueba.json (CA-08 y CA-09 de la ficha). Gasta tokens
import argparse
import json
import math
import re
import os
import time

import httpx

from src import config

API_URL = os.getenv("API_URL", "http://localhost:8000")

def preguntar(pregunta: str, conversacion_id: str | None = None) -> dict:
    r = httpx.post(f"{API_URL}/consulta", json={"pregunta": pregunta, "conversacion_id": conversacion_id}, timeout=90)
    datos = r.json()
    if r.status_code != 200:
        raise RuntimeError(datos["codigo"])
    return datos

def es_correcta(respuesta: str, esperado) -> bool:
    if esperado == "sin datos":
        return "no encontré" in respuesta
    #el numero tiene que aparecer completo: 22 no cuenta si dice 122
    numeros = re.findall(r"\d+", respuesta)
    valores = esperado.values() if isinstance(esperado, dict) else [esperado]
    return all(str(valor) in numeros for valor in valores)

def evaluar(preguntar, preguntas: list[dict], pausa: float = 0) -> list[dict]:
    filas = []
    for p in preguntas:
        inicio = time.perf_counter()
        try:
            r = preguntar(p["pregunta"], p.get("conversacion"))
            texto, ots, correcta = r["respuesta"], len(r["ots"]), es_correcta(r["respuesta"], p["esperado"])
        except Exception as error: #si falla la API la cuento como incorrecta y sigo con la otra
            texto, ots, correcta = f"ERROR: {type(error).__name__} {error}", 0, False
        segundos = time.perf_counter() - inicio
        filas.append({**p, "respuesta": texto, "ots": ots, "correcta": correcta, "segundos": segundos})
        print(f"[{'OK' if correcta else 'MAL'}] {p['pregunta']} ({segundos:.1f} s)")
        time.sleep(pausa)
    return filas

def guardar_informe(filas: list[dict], nombre: str = "resultado_evaluacion.md"):
    total = len(filas)
    correctas = sum(f["correcta"] for f in filas)
    rapidas = sum(f["segundos"] < 10 for f in filas)
    minimo = math.ceil(total * 0.9)
    lineas = [
        "# Resultado de la evaluación", "",
        f"Modelo: {config.MODELO_CHAT}", "",
        f"- Respuestas correctas: {correctas} de {total} (CA-09 pide {minimo})",
        f"- Respuestas en menos de 10 s: {rapidas} de {total} (CA-08 pide {minimo})", "",
        "| # | Pregunta | Esperado | Respuesta | OT de origen | Correcta | Segundos |", "|---|---|---|---|---|---|---|"
    ]
    for f in filas:
        respuesta = " ".join(f["respuesta"].replace("|", "/").split())
        lineas.append(f"| {f['id']} | {f['pregunta']} | {f['esperado']} | {respuesta} | {f['ots']} | {'Sí' if f['correcta'] else 'No'} | {f['segundos']:.1f} |")
    ruta = config.RAIZ_PROYECTO / "docs" / nombre
    ruta.write_text("\n".join(lineas) + "\n", encoding="utf-8")
    print(f"\nCorrectas: {correctas}/{total} | Menos de 10 s: {rapidas}/{total} | Guardado en {ruta}")

if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Evalúa la API (tiene que estar levantada) con las 10 preguntas de la ficha")
    parser.add_argument("--pausa", type=float, default=10, help="Segundos entre preguntas, para no pasar el límite de la API")
    parser.add_argument("--combinaciones", action="store_true", help="Usa las preguntas con filtros combinados y memoria")
    args = parser.parse_args()
    archivo, informe = ("preguntas_combinaciones.json", "resultado_combinaciones.md") if args.combinaciones else ("preguntas_prueba.json", "resultado_evaluacion.md")
    preguntas = json.loads((config.RAIZ_PROYECTO / "tests" / archivo).read_text(encoding="utf-8"))
    guardar_informe(evaluar(preguntar, preguntas, args.pausa), informe)
