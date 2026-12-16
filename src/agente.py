#Agente: entiende la pregunta y elige que herramienta usar. Los numeros los calcula pandas (servicios.py)
import argparse
import json
from datetime import date, datetime, timezone
from functools import lru_cache
from typing import Literal

from langchain_classic.agents import AgentExecutor, create_tool_calling_agent
from langchain_core.callbacks import UsageMetadataCallbackHandler #suma los tokens de todas las llamadas
from langchain_core.messages import AIMessage, HumanMessage
from langchain_core.tools import tool

from src import config, servicios
from src.llm import obtener_modelo_chat
from src.metricas import CronometroEtapas, guardar_jsonl, medir, resumir_uso
from src.prevencion_prompt_inyection import IntentoDeInyeccionError, filtrar_documentos, validar_pregunta
from src.prompts import PROMPT_AGENTE, VERSION_PROMPT_AGENTE
from src.rag_indexer import VectorStoreVacio, cargar_vectorstore
from src.utilidades import extraer_texto, formatear_contexto, fuentes_unicas

def delimitar(resultado: dict) -> dict:
    #Capa 2: marco donde empiezan y terminan los datos para que el modelo no los tome como ordenes
    return {**resultado, "texto": f"<datos>\n{resultado['texto']}\n</datos>"}

def quitar_marcas(texto: str) -> str:
    return texto.replace("<datos>", "").replace("</datos>", "").strip()

#=== Herramientas ===
#El modelo lee el nombre, los argumentos y la descripcion para decidir cual usar
#Las dos consultas aceptan los mismos filtros y se pueden combinar como sea
@tool
def materiales_usados(
    material: str = "", ot: str = "", mes: int = 0, anio: int = 0, jefe_de_grupo: str = "", cuadrilla: str = "",
    ramal: str = "", estacion: str = "", falla: str = "", enlace: str = "", km_desde: float = 0, km_hasta: float = 0,
    agrupar_por: Literal["material", "ot", "mes", "ramal", "estacion", "cuadrilla", "jefe_de_grupo", "falla"] = "material",
) -> dict:
    """Cantidad de materiales usados (tirafondo, perno, eclisa, riel, durmiente, placa, grasa) y en qué OT.
    Usar también para el detalle de una OT: entrega su km, estación, ramal, cuadrilla, falla y materiales.
    Combina los filtros que pida la pregunta y deja en "" o en 0 los demás. mes va de 1 a 12.
    Para un solo km usa el mismo valor en km_desde y km_hasta.
    agrupar_por separa las cantidades: "materiales por estación" es agrupar_por="estacion"."""
    return delimitar(servicios.consultar_materiales(
        material=material, agrupar_por=agrupar_por, ot=ot, mes=mes, anio=anio, jefe_de_grupo=jefe_de_grupo, cuadrilla=cuadrilla,
        ramal=ramal, estacion=estacion, falla=falla, enlace=enlace, km_desde=km_desde, km_hasta=km_hasta))

@tool
def trabajos_realizados(
    ot: str = "", mes: int = 0, anio: int = 0, jefe_de_grupo: str = "", cuadrilla: str = "", ramal: str = "",
    estacion: str = "", falla: str = "", enlace: str = "", km_desde: float = 0, km_hasta: float = 0,
) -> dict:
    """Cuántos trabajos (OT) o fallas hay y cuáles son. Entrega el total y el conteo por jefe de grupo, cuadrilla, ramal, estación, falla y mes.
    Sirve también para comparar quién o dónde hubo más.
    Combina los filtros que pida la pregunta y deja en "" o en 0 los demás. mes va de 1 a 12.
    Para un solo km usa el mismo valor en km_desde y km_hasta."""
    return delimitar(servicios.consultar_trabajos(
        ot=ot, mes=mes, anio=anio, jefe_de_grupo=jefe_de_grupo, cuadrilla=cuadrilla, ramal=ramal,
        estacion=estacion, falla=falla, enlace=enlace, km_desde=km_desde, km_hasta=km_hasta))

@tool
def inconsistencias_planillas() -> dict:
    """Revisa errores entre las planillas: materiales con OT inexistente, trabajos sin materiales y km de término menor que el de inicio."""
    return delimitar(servicios.revisar_inconsistencias())

@tool
def buscar_en_documentos(consulta: str) -> dict:
    """Busca en el manual, los procedimientos y las guías: cómo llenar, enviar, sincronizar y revisar formularios, cierre de OT,
    tipos de cuadrilla, turnos, capacitación y cómo se registran las fallas.
    Usar para preguntas de cómo se hace algo, requisitos, responsables o problemas. No sirve para contar trabajos ni materiales."""
    try:
        #RAG: busco los chunks parecidos y el agente redacta con ellos
        documentos = cargar_vectorstore().similarity_search(consulta, k=config.K_POR_DEFECTO)
    except VectorStoreVacio as error:
        #sin indice igual se pueden consultar las planillas
        return delimitar({"texto": str(error), "ots": []})
    seguros, _ = filtrar_documentos(documentos) #descarto los que traen prompt injection
    contexto, citas = formatear_contexto(seguros)
    return delimitar({"texto": contexto or "Sin resultados.", "ots": [], "fuentes": fuentes_unicas(citas), "citas": citas})

herramientas = [materiales_usados, trabajos_realizados, inconsistencias_planillas, buscar_en_documentos]
for herramienta in herramientas:
    herramienta.handle_validation_error = True #si el modelo manda mal un argumento, puede corregirlo

class ServicioAgente:

    def __init__(self, modelo, registrar: bool = True) -> None:
        self.registrar = registrar
        self.conversaciones = {} #id de la conversacion -> ultimos mensajes. Se borra al reiniciar la API
        self.ejecutor = AgentExecutor(
            agent=create_tool_calling_agent(modelo, herramientas, PROMPT_AGENTE),
            tools=herramientas,
            return_intermediate_steps=True, #para saber que herramienta uso
            max_iterations=config.MAX_ITERACIONES_AGENTE
        )

    def _recordar(self, conversacion_id: str | None, pregunta: str, respuesta: str) -> None:
        if not conversacion_id:
            return
        mensajes = self.conversaciones.pop(conversacion_id, [])
        mensajes += [HumanMessage(pregunta), AIMessage(respuesta[:600])] #recorto para no gastar tokens
        self.conversaciones[conversacion_id] = mensajes[-2 * config.TURNOS_MEMORIA:]
        if len(self.conversaciones) > 100: #borro la mas antigua para no llenar la memoria
            self.conversaciones.pop(next(iter(self.conversaciones)))

    def consultar(self, pregunta: str, conversacion_id: str | None = None) -> dict:
        tiempos: dict[str, float] = {}
        uso, cronometro = UsageMetadataCallbackHandler(), CronometroEtapas()
        try:
            #Etapa 0: Seguridad -> Ver si la pregunta tiene un ataque (antes de gastar tokens)
            with medir(tiempos, "seguridad"):
                validar_pregunta(pregunta)

            #Etapa 1: el agente elige la herramienta y redacta la respuesta
            salida = self.ejecutor.invoke(
                {
                    "entrada": pregunta,
                    "fecha": date.today().isoformat(),
                    "historial": self.conversaciones.get(conversacion_id, []) #para entender "¿y en octubre?"
                },
                config={"callbacks": [uso, cronometro]}
            )
        except Exception as error:
            #las bloqueadas y las que fallan tambien quedan en el registro
            estado = "bloqueada" if isinstance(error, IntentoDeInyeccionError) else "error"
            metricas = self._armar_metricas({**tiempos, **cronometro.tiempos}, uso)
            self._guardar_registro(pregunta, estado, {"detalle": type(error).__name__}, metricas)
            raise

        #Las OT y las fuentes salen de lo que devolvio la herramienta, no de lo que escribio el modelo
        pasos = [(accion.tool, obs) for accion, obs in salida["intermediate_steps"] if isinstance(obs, dict)]
        textos = [quitar_marcas(obs["texto"]) for _, obs in pasos]
        respuesta = extraer_texto(salida["output"])

        #Si llega al limite de vueltas LangChain responde en ingles
        if respuesta.startswith("Agent stopped"):
            respuesta = "No pude completar la consulta. Intenta con una pregunta más específica."

        #Si no hay datos devuelvo el texto de la herramienta, asi el modelo no puede inventar una cifra
        if textos and all(texto.startswith("no encontré") for texto in textos):
            respuesta = "\n".join(dict.fromkeys(textos))

        metricas = self._armar_metricas({**tiempos, **cronometro.tiempos}, uso)
        resultado = {
            "respuesta": respuesta,
            "ots": list(dict.fromkeys(ot for _, obs in pasos for ot in obs["ots"])),
            "herramienta": pasos[-1][0] if pasos else None,
            "fuentes": list(dict.fromkeys(f for _, obs in pasos for f in obs.get("fuentes", []))),
            "citas": [c for _, obs in pasos for c in obs.get("citas", [])], #a que documento corresponde cada [1], [2]...
        }
        self._recordar(conversacion_id, pregunta, respuesta)
        #las citas no van al registro porque son textos largos
        self._guardar_registro(pregunta, "ok", {c: v for c, v in resultado.items() if c != "citas"}, metricas)
        return {**resultado, "metricas": metricas}

    @staticmethod
    def _armar_metricas(tiempos: dict, uso: UsageMetadataCallbackHandler) -> dict:
        #el agente llama al modelo mas de una vez, aqui junto los tokens de todas
        claves = ["input_tokens", "output_tokens", "total_tokens"]
        tokens, costo = resumir_uso({c: sum(u[c] for u in uso.usage_metadata.values()) for c in claves})
        return {
            "tiempo_ms": {etapa: round(seg * 1000, 2) for etapa, seg in tiempos.items()},
            "tiempo_total_ms": round(sum(tiempos.values()) * 1000, 2),
            "tokens": tokens,
            "costo_estimado_usd": costo,
            "version_prompt": VERSION_PROMPT_AGENTE
        }

    def _guardar_registro(self, pregunta: str, estado: str, resultado: dict, metricas: dict) -> None:
        if not self.registrar:
            return
        #OJO: guarda la pregunta completa porque los datos son simulados. Con datos reales habria que ocultar los nombres
        registro = {
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "estado": estado,
            "pregunta": pregunta,
            **resultado,
            **metricas
        }
        try:
            guardar_jsonl(registro, "registro_agente.jsonl")
        except OSError as error:
            print(f"No se pudo guardar el registro del agente: {error}")

@lru_cache(maxsize=1)
def obtener_agente() -> ServicioAgente:
    return ServicioAgente(obtener_modelo_chat())

if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Haz una pregunta sobre las planillas o los formularios")
    parser.add_argument("pregunta", help="Pregunta entre comillas")
    args = parser.parse_args()
    try:
        print(json.dumps(obtener_agente().consultar(args.pregunta), ensure_ascii=False, indent=2))
    except IntentoDeInyeccionError as error:
        print(f"[BLOQUEADO] {error}")
