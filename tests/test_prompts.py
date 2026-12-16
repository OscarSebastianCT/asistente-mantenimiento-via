#Pruebas de los prompts (R4): system y human separados, y la respuesta se procesa como texto
from src.prompts import PROMPT_AGENTE, PROMPT_RAG
from src.utilidades import extraer_texto

def test_prompt_rag_separa_system_y_human():
    sistema, humano = PROMPT_RAG.invoke({"contexto": "dato de prueba", "pregunta": "mi pregunta"}).to_messages()
    assert sistema.type == "system" and humano.type == "human"
    #la pregunta y el contexto nunca van dentro de las instrucciones
    assert "mi pregunta" not in sistema.content and "dato de prueba" not in sistema.content
    assert "<contexto>\ndato de prueba\n</contexto>" in humano.content

def test_prompt_agente_separa_system_y_human():
    mensajes = PROMPT_AGENTE.invoke({"fecha": "2026-12-16", "entrada": "mi pregunta", "agent_scratchpad": []}).to_messages()
    assert [m.type for m in mensajes] == ["system", "human"]
    assert "mi pregunta" not in mensajes[0].content

def test_la_respuesta_se_procesa_como_texto():
    #Gemini puede devolver un texto o una lista de bloques
    assert extraer_texto(" hola ") == "hola"
    assert extraer_texto([{"type": "text", "text": "hola"}, {"type": "thinking", "thinking": "..."}]) == "hola"
