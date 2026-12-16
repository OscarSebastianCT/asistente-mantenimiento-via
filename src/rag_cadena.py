import argparse #leer los argumentos de la terminal
import json
from datetime import datetime, timezone
from functools import lru_cache
from typing import Any

from langchain_core.output_parsers import StrOutputParser
from langchain_core.runnables import Runnable, RunnableLambda, RunnablePassthrough

from src import config
from src.llm import obtener_modelo_chat
from src.metricas import guardar_jsonl, medir, resumir_uso
from src.prevencion_prompt_inyection import IntentoDeInyeccionError, filtrar_documentos, validar_pregunta
from src.prompts import PROMPT_RAG, SIN_INFORMACION, VERSION_PROMPT_RAG
from src.rag_indexer import cargar_vectorstore
from src.utilidades import extraer_texto, formatear_contexto, fuentes_unicas

class ServicioRAG:

    def __init__(
        self,
        vector_store: Any,
        modelo: Any,
        k: int = config.K_POR_DEFECTO,
        tipo_busqueda: str = config.TIPO_BUSQUEDA,
        registrar: bool = True
    ) -> None:
        self.vector_store = vector_store
        self.modelo = modelo
        self.k = k
        self.tipo_busqueda = tipo_busqueda
        self.registrar = registrar
    
    #consultar: Etapa 0 (seguridad), Etapa 1(busqueda vectorial), Etapa 2 (generación prompt), Etapa 3 (consulta al llm)
    def consultar(self, pregunta: str, k: int | None = None) -> dict:
        k = k or self.k #si no mandan k, uso el de la configuracion
        tiempos: dict[str, float] = {}

        #Etapa 0: Seguridad -> Ver si la pregunta tiene un ataque
        with medir(tiempos, "seguridad"):
            validar_pregunta(pregunta)
        
        #Etapa 1: embedding pregunta + Búsqueda vectorial en Chroma
        with medir(tiempos, "busqueda"):
            retriever = self.vector_store.as_retriever(
                search_type=self.tipo_busqueda, #similarity, MMR
                search_kwargs={"k": k}
            )
            documentos = retriever.invoke(pregunta)
        
        #Etapa 2: Armado de Prompt
        with medir(tiempos, "armado_prompt"):
            documentos, descartados = filtrar_documentos(documentos) #Descartar aquellos que tengan prompt inyection
            contexto, citas = formatear_contexto(documentos) #Texto con el contexto para enviar al prompt
            mensajes = PROMPT_RAG.invoke({"contexto": contexto, "pregunta": pregunta}) #Generamos el prompt con el contexto y la pregunta
        
        #Etapa 3: Generación de respuesta con Gemini
        mensaje_ia = None
        with medir(tiempos, "generacion"):
            if documentos:
                mensaje_ia = self.modelo.invoke(mensajes)
        
        #Si no hubo chunks (o todos se descartaron) NO LLAMO AL MODELO
        respuesta = extraer_texto(mensaje_ia.content) if mensaje_ia else SIN_INFORMACION

        tokens, costo = resumir_uso(getattr(mensaje_ia, "usage_metadata", None)) #Costo y tokens de consulta al LLM (no incluye embedding)

        resultado = {
            "respuesta": respuesta,
            "fuentes": fuentes_unicas(citas),
            "citas": citas,
            "metricas": {
                "tiempo_ms": {etapa: round(seg * 1000, 2) for etapa, seg in tiempos.items()},
                "tiempo_total_ms": round(sum(tiempos.values()) * 1000, 2),
                "tokens": tokens,
                "costo_estimado_usd": costo,
                "k": k,
                "chunks_descartados": len(descartados),
                "version_prompt": VERSION_PROMPT_RAG
            }
        }

        if self.registrar:
            self._guardar_registro(pregunta, resultado)
        return resultado
    
    @staticmethod
    def _guardar_registro(pregunta: str, resultado: dict) -> None:
        registro = {
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "pregunta": pregunta,
            "respuesta": resultado["respuesta"],
            "fuentes": resultado["fuentes"],
            **resultado["metricas"],
        }
        try:
            guardar_jsonl(registro, "registro_rag.jsonl")
        except OSError as error:
            print(f"No se pudo guardar el registro RAG: {error}")
    
    def invoke(self, pregunta: str) -> tuple[str, list[str]]:
        resultado = self.consultar(pregunta)
        return resultado["respuesta"], resultado["fuentes"]

@lru_cache(maxsize=1)
def obtener_servicio_rag() -> ServicioRAG:
    return ServicioRAG(vector_store=cargar_vectorstore(), modelo=obtener_modelo_chat())

def construir_cadena_lcel(retriever: Runnable, modelo: Any) -> Runnable:
    #Construir una cadena RAG operador | (pipe) de LCEL (Langchain Expression Language)
    solo_contexto = RunnableLambda(lambda docs: formatear_contexto(docs)[0])
    return(
        {"contexto": retriever | solo_contexto, "pregunta": RunnablePassthrough()}
        | PROMPT_RAG
        | modelo
        | StrOutputParser()
    )


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Haz una pregunta al RAG del manual")
    parser.add_argument("pregunta", help="Pregunta en lenguaje natural, debe estar entre comillas")

    parser.add_argument("--lcel", action="store_true", help="Usa la versión LCEL (sin métricas) para la cadena")

    args = parser.parse_args()

    servicio = obtener_servicio_rag()
    
    if args.lcel:
        retriever = servicio.vector_store.as_retriever(search_kwargs={"k": config.K_POR_DEFECTO})
        cadena = construir_cadena_lcel(retriever, servicio.modelo)
        print(cadena.invoke(args.pregunta))
    else : 
        try:
            resultado = servicio.consultar(args.pregunta, k=config.K_POR_DEFECTO)
            print(json.dumps(resultado, ensure_ascii=False, indent=2))
        except IntentoDeInyeccionError as error:
            print(f"[BLOQUEADO] {error}")