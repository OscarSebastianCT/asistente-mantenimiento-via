#Patron Singleton: que garantiza que solamente 1 vez se va a crear una instancia por cada aplicación

from functools import lru_cache # que se cree una sola vez la instancia de chat/embedding

from langchain_google_genai import ChatGoogleGenerativeAI, GoogleGenerativeAIEmbeddings

from src import config #load_dotenv

@lru_cache(maxsize=1)
def obtener_modelo_chat() -> ChatGoogleGenerativeAI:
    config.verificar_api_key()
    return ChatGoogleGenerativeAI(model=config.MODELO_CHAT)

@lru_cache(maxsize=1)
def obtener_embeddings() -> GoogleGenerativeAIEmbeddings:
    config.verificar_api_key()
    return GoogleGenerativeAIEmbeddings(model=config.MODELO_EMBEDDINGS)