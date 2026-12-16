#Cosas que comparten las pruebas: modelo y embeddings de mentira. No gastan tokens ni necesitan la llave
import pytest
from langchain_core.embeddings import DeterministicFakeEmbedding
from langchain_core.language_models.fake_chat_models import FakeMessagesListChatModel
from langchain_core.messages import AIMessage

from src import config, rag_indexer
from src.agente import ServicioAgente

class ModeloFalso(FakeMessagesListChatModel):
    def bind_tools(self, tools, **kwargs):
        return self

def mensaje(texto="", herramienta=None, **argumentos):
    """Imita lo que responde Gemini: un texto o la llamada a una herramienta"""
    return AIMessage(
        content=texto,
        tool_calls=[{"name": herramienta, "args": argumentos, "id": "1"}] if herramienta else [],
        response_metadata={"model_name": "falso"},
        usage_metadata={"input_tokens": 100, "output_tokens": 10, "total_tokens": 110}
    )

def crear_agente(*mensajes, registrar=False):
    return ServicioAgente(ModeloFalso(responses=list(mensajes)), registrar=registrar)

@pytest.fixture(autouse=True)
def sin_gemini(monkeypatch, tmp_path):
    #los embeddings son inventados y los registros van a una carpeta temporal
    monkeypatch.setenv("GEMINI_API_KEY", "llave-de-prueba")
    monkeypatch.setattr(rag_indexer, "GoogleGenerativeAIEmbeddings", lambda model: DeterministicFakeEmbedding(size=64))
    monkeypatch.setattr(config, "CARPETA_LOGS", tmp_path / "logs")
