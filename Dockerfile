FROM python:3.12-slim

# Para ver los mensajes de inmediato en la terminal
ENV PYTHONUNBUFFERED=1

WORKDIR /app

# Primero las dependencias: si solo cambia el código, Docker no las vuelve a instalar
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY src/ src/
COPY api/ api/
COPY data/ data/
COPY docs/corpus/ docs/corpus/

# Usuario sin permisos de administrador. Solo puede escribir en el índice y los registros
RUN useradd --create-home --uid 10001 app && mkdir -p chroma_db logs && chown app chroma_db logs
USER app

EXPOSE 8000

# Indexa el corpus (si no hay cambios no gasta tokens) y levanta la API.
# Con ";" la API levanta igual aunque falle la indexación
CMD ["sh", "-c", "python -m src.rag_indexer; exec uvicorn api.main:app --host 0.0.0.0 --port 8000"]
