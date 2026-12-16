#Pruebas de las consultas con pandas (CA-02 a CA-07 de la ficha). No usan la API, no gastan tokens
from src.servicios import consultar_materiales, consultar_trabajos, revisar_inconsistencias

def test_tirafondos_noviembre(): #CA-02
    assert "Tirafondo: 175. En 24 OT." in consultar_materiales("tirafondos", mes=11, anio=2026)["texto"]

def test_materiales_de_una_ot(): #CA-03
    r = consultar_materiales(ot="4500102")
    for dato in ["Perno: 8", "Eclisa: 2", "Riel: 2", "km 125.5", "Riel con desgaste"]:
        assert dato in r["texto"]
    assert r["ots"] == ["4500102"]

def test_fallas_por_km(): #CA-04
    r = consultar_trabajos(km_desde=120, km_hasta=130)
    assert len(r["ots"]) == 10
    assert "4500102" in r["ots"] and "4500197" in r["ots"]

def test_trabajos_jefe_de_grupo(): #CA-05
    r = consultar_trabajos(jefe_de_grupo="Pablo Rojas", mes=11, anio=2026)
    assert "22 trabajos" in r["texto"] and "Pampa: 5" in r["texto"]
    assert len(r["ots"]) == 22

def test_ot_que_no_existe(): #CA-06
    r = consultar_materiales(ot="9999999")
    assert "no encontré" in r["texto"] and r["ots"] == []

def test_jefe_que_no_existe(): #CA-07
    r = consultar_trabajos(jefe_de_grupo="Pedro Soto", mes=11, anio=2026)
    assert "no encontré" in r["texto"] and r["ots"] == []

def test_otras_preguntas_de_la_ficha():
    assert "Durmiente: 9." in consultar_materiales("durmientes", mes=10, anio=2026)["texto"]
    assert "Eclisa: 33." in consultar_materiales("eclisas", mes=11, anio=2026)["texto"]
    assert "Grasa: 32." in consultar_materiales("grasa")["texto"]
    assert "13 trabajos" in consultar_trabajos(cuadrilla="Cuadrilla 2", mes=10, anio=2026)["texto"]

def test_ot_sin_materiales():
    r = consultar_materiales(ot="4500107")
    assert "No tiene materiales" in r["texto"] and r["ots"] == ["4500107"]

def test_nombre_que_coincide_con_varios():
    assert "Indica cuál" in consultar_trabajos(cuadrilla="Cuadrilla")["texto"]

def test_inconsistencias(): #RF-06
    r = revisar_inconsistencias()
    assert "no existe en Trabajos: 1 (4500999)" in r["texto"]
    assert "Trabajos sin materiales: 4" in r["texto"]
    assert "4500110" in r["ots"]

def test_resumen_de_trabajos():
    r = consultar_trabajos(mes=11, anio=2026)
    assert "Pablo Rojas: 22" in r["texto"]
    assert f"Total: {len(r['ots'])} trabajos" in r["texto"]
    assert "no encontré" in consultar_trabajos(mes=1, anio=2020)["texto"]
