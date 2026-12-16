#Encargado de indexar nuestros documentos/chunks del corpues hacia Chroma
import argparse #lee las opciones que se escriben en la terminal. python3 src/rag_indexer.py --reiniciar
import hashlib #"huellas" -> IDs
import os
from langchain_text_splitters import RecursiveCharacterTextSplitter #función dividir chunks
from langchain_google_genai import GoogleGenerativeAIEmbeddings #Embeddings de Gemini
from langchain_chroma import Chroma #Vector Store
from langchain_core.documents import Document #Documento
from pypdf import PdfReader #lee los PDF

from src import config # carga .env (load_dotenv)

CARPETA_CORPUS = str(config.CARPETA_CORPUS)
CARPETA_DB = str(config.CARPETA_VECTORSTORE)
MODELO_EMBEDDINGS = config.MODELO_EMBEDDINGS
CHUNK_SIZE = int(config.CHUNK_SIZE)
CHUNK_OVERLAP = int(config.CHUNK_OVERLAP)

class VectorStoreVacio(Exception):
    """
    Crea una excepción para avisar que todavía no hay nada en el corpus
    """

def leer_archivo(ruta):
    if ruta.lower().endswith(".pdf"):
        #los PDF escaneados no traen texto, solo sirven los que se pueden seleccionar
        return "\n".join(pagina.extract_text() or "" for pagina in PdfReader(ruta).pages)
    with open(ruta, "r", encoding="utf-8") as f:
        return f.read()

def cargar_documentos(carpeta=CARPETA_CORPUS):
    documentos = []

    for nombre in sorted(os.listdir(carpeta)):
        if not nombre.lower().endswith((".txt", ".pdf")):
            continue # Ignoro cualquier archivo que no sea txt o pdf
        
        ruta = os.path.join(carpeta, nombre) #"docs/corpus" + "manual.txt"
        contenido = leer_archivo(ruta)
        if not contenido.strip():
            print(f"Sin texto, se omite: {nombre}")
            continue

        documentos.append(Document(page_content=contenido, metadata={"fuente": nombre}))
        print(f"Cargado: {nombre} ({len(contenido)} caracteres)")
    
    return documentos

def verificar_integridad(chunks, corpus_original):
    vacios = [i for i, c in enumerate(chunks) if not c.page_content.strip()] #guarda los indices de los chunks vacíos

    textos = [c.page_content for c in chunks] #guarda la lista de textos

    hay_duplicados = len(textos) != len(set(textos))

    if vacios:
        raise ValueError(f"Se detectaron chunks vacíos en los índices: {vacios}")
    
    if hay_duplicados:
        print("Advertencia: Se detectaron chunks duplicados.")
    
    #Total de caracteres de chunks vs corpus original
    total_chars_chunks = sum(len(c.page_content) for c in chunks)
    total_chars_corpus = sum(len(d) for d in corpus_original)

    print(f"Integridad | Chunks: {len(chunks)} | Caracteres (corpus/chunks): {total_chars_corpus} / {total_chars_chunks}")

def generar_ids(chunk):
    """
    chunk = Document(page_content="Este es el contenido del chunk", metadata={"fuente": "manual.txt"})
    -> manual.txt_231212dsdsd12
    """
    fuente = chunk.metadata.get("fuente", "desconocida")

    #Incluimos la fuente para que si acaso tenemos el mismo texto en dos archivos distintos, estos tengan ids diferentes
    texto = f"{fuente}|{chunk.page_content}".encode("utf-8")
    huella = hashlib.sha256(texto).hexdigest()[:16]

    return f"{fuente}_{huella}"

def indexar_corpus(corpus, persist_directory=CARPETA_DB, chunk_size=CHUNK_SIZE, chunk_overlap=CHUNK_OVERLAP, es_documento=False):
    splitter = RecursiveCharacterTextSplitter(
        chunk_size=chunk_size,
        chunk_overlap=chunk_overlap
    )

    if not es_documento:
        chunks = splitter.create_documents(corpus) #Recibe textos (strings)
        textos_originales = corpus
    else:
        chunks = splitter.split_documents(corpus) #Recibe Documents y CONSERVA la metadata (fuente)
        textos_originales = [d.page_content for d in corpus]
    
    verificar_integridad(chunks, textos_originales)

    #Diccionario de ids. 
    #{"manual.txt_231212dsdsd12": Document(...), "manual.txt_2222111111212": Document(...)}
    chunks_por_id = {generar_ids(chunk): chunk for chunk in chunks}

    config.verificar_api_key() #avisa si falta la llave
    embeddings = GoogleGenerativeAIEmbeddings(model=MODELO_EMBEDDINGS)
    vector_store = Chroma(persist_directory=persist_directory, embedding_function=embeddings)
    guardados = vector_store.get()
    ids_guardados = set(guardados["ids"])

    #Nuevos: están en el corpus pero no en Chroma, si hay que calcular el embedding
    ids_nuevos = [id_ for id_ in chunks_por_id if id_ not in ids_guardados]

    #Obsoletos: estan en Chroma pero ya no en el corpus (se edito o se borro el documento)
    ids_obsoletos = [id_ for id_ in ids_guardados if id_ not in chunks_por_id]
    if ids_obsoletos:
        vector_store.delete(ids=ids_obsoletos)

    sin_cambios = len(chunks_por_id) - len(ids_nuevos)
    print(f"Chunks nuevos: {len(ids_nuevos)} | Sin cambios: {sin_cambios} | Obsoletos borrados: {len(ids_obsoletos)}")

    if ids_nuevos:
        vector_store.add_documents(
            documents=[chunks_por_id[id_] for id_ in ids_nuevos], #Enviando la lista de todos los Document
            ids = ids_nuevos #El listado de los ids
        )
    else:
        print("No hay chunks nuevos: no se gastaron tokens")
    
    print(f"Chunks indexados: {vector_store._collection.count()}")
    return vector_store

def cargar_vectorstore(persist_directory=CARPETA_DB):
    if not os.path.exists(persist_directory): #Si no existe la carpeta
        raise VectorStoreVacio("No existe la base vectorial. Ejecuta primero: python -m src.rag_indexer")
    
    config.verificar_api_key() #avisa si falta la llave
    embeddings = GoogleGenerativeAIEmbeddings(model=MODELO_EMBEDDINGS)
    vector_store = Chroma(persist_directory=persist_directory, embedding_function=embeddings)

    if vector_store._collection.count() == 0: #SI no hay nada en Chroma
        raise VectorStoreVacio("La base vectorial está vacía. Ejecuta primero: python -m src.rag_indexer")
    
    return vector_store

def inspeccionar_chunks(vector_store):
    datos = vector_store.get() #datos["ids"], datos["documents"], datos["metadatas"]
    total = len(datos["ids"])
    print(f"-- INVENTARIO DE CHUNKS EN CHROMA (Total: {total}) --")

    for i, (chunk_id, texto, meta) in enumerate(zip(datos["ids"], datos["documents"], datos["metadatas"]), start=1):
        print(f"[{i}] ID: {chunk_id}")
        print(f"Fuente/Metadata: {meta}")
        print(f"Contenido: {texto.replace("\n", " ")[:100]} \n")

def buscar_similares(vector_store, pregunta, k=config.K_POR_DEFECTO):
    """Busqueda de prueba: muestra los chunks recuperados sin llamar al LLM"""
    resultados = vector_store.similarity_search_with_score(pregunta, k=k)
    print(f"-- BÚSQUEDA: {pregunta} (k={k}) --")
    for i, (doc, distancia) in enumerate(resultados, start=1):
        #distancia: mientras mas chica, mas parecido
        print(f"[{i}] {doc.metadata.get('fuente')} | distancia: {distancia:.4f}")
        print(f"    {' '.join(doc.page_content.split())[:200]}\n")
    return resultados

if __name__ == "__main__":
    #Opciones en la terminal: argparse
    parser = argparse.ArgumentParser(
        description="Indexa los documentos de docs/corpus en Chroma"
    )

    parser.add_argument("--inspeccionar", action="store_true", help="Listas todos los chunks guardados")
    parser.add_argument("--buscar", metavar="PREGUNTA", help="Muestra los chunks más parecidos a la pregunta")

    opciones = parser.parse_args() #identificar las opciones que agregamos en terminal. python3 -m src.rag_indexer --inspeccionar

    if opciones.inspeccionar:
        vs = cargar_vectorstore(CARPETA_DB)
        inspeccionar_chunks(vs)
    elif opciones.buscar:
        buscar_similares(cargar_vectorstore(CARPETA_DB), opciones.buscar)
    else:
        documentos = cargar_documentos(CARPETA_CORPUS)
        indexar_corpus(
            corpus= documentos,
            persist_directory=CARPETA_DB,
            chunk_size=CHUNK_SIZE,
            chunk_overlap=CHUNK_OVERLAP,
            es_documento=True
        )
