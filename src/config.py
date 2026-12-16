import os
from pathlib import Path

from dotenv import load_dotenv

class ConfiguracionError(RuntimeError):
    """
    Se lanza cuando hay alguna configuración obligatoria que no tengo.
    """

RAIZ_PROYECTO: Path = Path(__file__).resolve().parent.parent

load_dotenv(RAIZ_PROYECTO / ".env")

#Carpetas
CARPETA_CORPUS: Path = Path(os.getenv("CARPETA_CORPUS", RAIZ_PROYECTO / "docs" / "corpus"))
CARPETA_VECTORSTORE: Path = Path(os.getenv("CARPETA_VECTORSTORE", RAIZ_PROYECTO / "chroma_db"))
CARPETA_LOGS: Path = Path(os.getenv("CARPETA_LOGS", RAIZ_PROYECTO / "logs"))
RUTA_PLANILLAS: Path = Path(os.getenv("RUTA_PLANILLAS", RAIZ_PROYECTO / "data" / "planillas_simuladas.xlsx"))

#Modelos
MODELO_CHAT: str = os.getenv("MODELO_CHAT", "gemini-3.5-flash-lite")
MODELO_EMBEDDINGS: str = os.getenv("MODELO_EMBEDDINGS", "models/gemini-embedding-001")

#Parámetros en RAG
CHUNK_SIZE: int = int(os.getenv("CHUNK_SIZE", "600"))
CHUNK_OVERLAP: int = int(os.getenv("CHUNK_OVERLAP", "80"))
K_POR_DEFECTO: int = int(os.getenv("K_POR_DEFECTO", "4"))
TIPO_BUSQUEDA: str = os.getenv("TIPO_BUSQUEDA", "similarity")

#Tarifas
TARIFA_ENTRADA_X1M: float = float(os.getenv("TARIFA_ENTRADA_X1M", "0.30"))
TARIFA_SALIDA_X1M: float = float(os.getenv("TARIFA_SALIDA_X1M", "2.50"))

#Agente
MAX_ITERACIONES_AGENTE: int = int(os.getenv("MAX_ITERACIONES_AGENTE", "4")) #para que no se quede dando vueltas gastando tokens

TURNOS_MEMORIA: int = int(os.getenv("TURNOS_MEMORIA", "3")) #cuantas preguntas anteriores recuerda

#langchain-google-genai -> directamente revisa en las variables de entorno: GOOGLE_API_KEY o GEMINI_API_KEY
def verificar_api_key() -> None:
    if not(os.getenv("GOOGLE_API_KEY") or os.getenv("GEMINI_API_KEY")):
        raise ConfiguracionError(
            "No se encontró la API KEY."
        )