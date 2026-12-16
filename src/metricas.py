"""
metricas.py — Latencia, tokens y costo de cada consulta (observabilidad).
"""

import json
import time
from contextlib import contextmanager
from pathlib import Path
from typing import Iterator

from langchain_core.callbacks import BaseCallbackHandler

from src import config


@contextmanager
def medir(tiempos: dict, etapa: str) -> Iterator[None]:
    inicio = time.perf_counter()
    try:
        yield
    finally:
        tiempos[etapa] = time.perf_counter() - inicio


def aprox_tokens(texto: str) -> int:
    return len(texto) // 4


def calcular_costo(
    tokens_entrada: int,
    tokens_salida: int,
    tarifa_entrada_x1M: float = config.TARIFA_ENTRADA_X1M,
    tarifa_salida_x1M: float = config.TARIFA_SALIDA_X1M,
) -> float:
    costo_entrada = (tokens_entrada / 1_000_000) * tarifa_entrada_x1M
    costo_salida = (tokens_salida / 1_000_000) * tarifa_salida_x1M
    return round(costo_entrada + costo_salida, 6)


def resumir_uso(usage_metadata: dict | None) -> tuple[dict | None, float | None]:
    if not usage_metadata:
        return None, None
    tokens = {
        "entrada": int(usage_metadata.get("input_tokens", 0)),
        "salida": int(usage_metadata.get("output_tokens", 0)),
        "total": int(usage_metadata.get("total_tokens", 0)),
    }
    costo = calcular_costo(tokens["entrada"], tokens["salida"])
    return tokens, costo


def guardar_jsonl(registro: dict, nombre_archivo: str) -> Path:
    config.CARPETA_LOGS.mkdir(parents=True, exist_ok=True)
    ruta = config.CARPETA_LOGS / nombre_archivo
    with open(ruta, "a", encoding="utf-8") as archivo:
        # ensure_ascii=False conserva acentos y ñ legibles.
        # default=str convierte a texto lo que JSON no sepa serializar (fechas, objetos).
        archivo.write(json.dumps(registro, ensure_ascii=False, default=str) + "\n")
    return ruta


class CronometroEtapas(BaseCallbackHandler):
    """Mide cuanto demora el modelo y cuanto las herramientas dentro del agente."""

    def __init__(self) -> None:
        self.tiempos = {"modelo": 0.0, "herramientas": 0.0}
        self.inicios = {}

    def _partir(self, etapa, run_id):
        self.inicios[run_id] = (etapa, time.perf_counter())

    def _terminar(self, run_id):
        if run_id in self.inicios:
            etapa, inicio = self.inicios.pop(run_id)
            self.tiempos[etapa] += time.perf_counter() - inicio

    #LangChain llama solo a estos metodos cuando empieza y termina cada paso
    def on_chat_model_start(self, *args, run_id, **kwargs):
        self._partir("modelo", run_id)

    def on_llm_end(self, *args, run_id, **kwargs):
        self._terminar(run_id)

    def on_llm_error(self, *args, run_id, **kwargs):
        self._terminar(run_id)

    def on_tool_start(self, *args, run_id, **kwargs):
        self._partir("herramientas", run_id)

    def on_tool_end(self, *args, run_id, **kwargs):
        self._terminar(run_id)

    def on_tool_error(self, *args, run_id, **kwargs):
        self._terminar(run_id)
