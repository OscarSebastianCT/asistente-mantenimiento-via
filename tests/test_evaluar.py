#Pruebas de la comparacion de respuestas en la evaluacion
from src.evaluar import es_correcta, evaluar

def test_compara_numeros_completos():
    assert es_correcta("Se usaron 175 tirafondos.", 175)
    assert not es_correcta("Se usaron 1175 tirafondos.", 175)
    assert es_correcta("8 pernos, 2 eclisas y 2 rieles", {"Perno": 8, "Eclisa": 2, "Riel": 2})
    assert es_correcta("no encontré la OT", "sin datos")

def test_si_falla_una_pregunta_sigue_con_la_otra():
    def api_falsa(pregunta, conversacion_id=None):
        if pregunta == "a":
            raise RuntimeError("modelo_no_disponible")
        return {"respuesta": "Son 22", "ots": ["1"]}
    filas = evaluar(api_falsa, [{"id": 1, "pregunta": "a", "esperado": 1}, {"id": 2, "pregunta": "b", "esperado": 22}])
    assert [f["correcta"] for f in filas] == [False, True]
