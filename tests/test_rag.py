#Pruebas del corpus, la indexacion y la busqueda (R6)
from langchain_core.documents import Document

from src import agente, rag_indexer
from src.rag_cadena import ServicioRAG, construir_cadena_lcel
from src.rag_indexer import buscar_similares, cargar_documentos, indexar_corpus
from tests.conftest import ModeloFalso, mensaje

def indexar(documentos, carpeta):
    return indexar_corpus(documentos, persist_directory=str(carpeta), es_documento=True)

def test_corpus_tiene_al_menos_3_documentos():
    assert len(cargar_documentos()) >= 3

def test_reindexar_no_duplica(tmp_path):
    documentos = cargar_documentos()
    primera = indexar(documentos, tmp_path)._collection.count()
    segunda = indexar(documentos, tmp_path)._collection.count()
    assert primera == segunda > 0

def test_borra_los_chunks_de_documentos_eliminados(tmp_path):
    a = Document(page_content="texto a", metadata={"fuente": "a.txt"})
    b = Document(page_content="texto b", metadata={"fuente": "b.txt"})
    indexar([a, b], tmp_path)
    guardados = indexar([a], tmp_path).get()
    assert [m["fuente"] for m in guardados["metadatas"]] == ["a.txt"]

def test_busqueda_muestra_los_chunks(tmp_path, capsys):
    vs = indexar(cargar_documentos(), tmp_path)
    assert len(buscar_similares(vs, "formularios sin señal", k=3)) == 3
    assert "[3]" in capsys.readouterr().out

def test_rag_responde_con_citas(tmp_path):
    vs = indexar(cargar_documentos(), tmp_path)
    r = ServicioRAG(vs, ModeloFalso(responses=[mensaje("Dos fotos [1].")]), registrar=False).consultar("¿Cuántas fotos se exigen?")
    assert r["respuesta"] == "Dos fotos [1]." and len(r["citas"]) == 4 and r["fuentes"]

def test_cadena_lcel(tmp_path):
    vs = indexar(cargar_documentos(), tmp_path)
    cadena = construir_cadena_lcel(vs.as_retriever(), ModeloFalso(responses=[mensaje("Dos fotos.")]))
    assert cadena.invoke("¿Cuántas fotos se exigen?") == "Dos fotos."

def test_el_agente_busca_en_los_documentos(tmp_path, monkeypatch):
    vs = indexar(cargar_documentos(), tmp_path)
    monkeypatch.setattr(agente, "cargar_vectorstore", lambda: vs)
    r = agente.buscar_en_documentos.invoke({"consulta": "fotos"})
    assert "[1]" in r["texto"] and r["fuentes"] and r["citas"][0]["numero"] == 1

def test_sin_indice_avisa_y_no_se_cae(tmp_path, monkeypatch):
    monkeypatch.setattr(agente, "cargar_vectorstore", lambda: rag_indexer.cargar_vectorstore(str(tmp_path / "no_existe")))
    assert "No existe la base vectorial" in agente.buscar_en_documentos.invoke({"consulta": "fotos"})["texto"]
