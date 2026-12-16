#Reviso los filtros combinados de a dos y de a tres, comparando con una cuenta hecha aparte, fila por fila
from itertools import combinations

import pytest

from src.servicios import cargar_planillas, consultar_materiales, consultar_trabajos

#filtro -> (un valor de ejemplo, como saber si una fila cumple)
FILTROS = {
    "mes": (10, lambda t: t["Fecha Inicio"].month == 10),
    "jefe_de_grupo": ("Marta Godoy", lambda t: t["Jefe de grupo"] == "Marta Godoy"),
    "cuadrilla": ("Cuadrilla 2", lambda t: t["Cuadrilla"] == "Cuadrilla 2"),
    "ramal": ("principal baja", lambda t: t["Ramal"] == "RPPAL-BAJA"),
    "estacion": ("ohiggins", lambda t: t["Estación"] == "O'Higgins"),
    "falla": ("eclisa", lambda t: t["Descripción de falla"] == "Eclisa suelta"),
    "km": ((50, 130), lambda t: 50 <= t["Km Inicio"] <= 130),
}
COMBINACIONES = [c for n in (1, 2, 3) for c in combinations(FILTROS, n)]

@pytest.mark.parametrize("nombres", COMBINACIONES, ids="+".join)
def test_combinacion(nombres):
    argumentos = {}
    for nombre in nombres:
        valor = FILTROS[nombre][0]
        argumentos.update({"km_desde": valor[0], "km_hasta": valor[1]} if nombre == "km" else {nombre: valor})

    trabajos, materiales = cargar_planillas()
    filas = [t for _, t in trabajos.iterrows() if all(FILTROS[n][1](t) for n in nombres)]
    esperadas = {str(t["Orden de trabajo"]) for t in filas}
    assert set(consultar_trabajos(**argumentos)["ots"]) == esperadas

    #los materiales de una OT que no esta en Trabajos solo cuentan cuando se filtra unicamente por fecha
    suma = 0
    for _, m in materiales.iterrows():
        en_fecha = "mes" not in nombres or m["Fecha Inicio"].month == 10
        solo_fecha = nombres == ("mes",)
        if m["Materiales"] == "Perno" and en_fecha and (solo_fecha or str(m["Orden de trabajo"]) in esperadas):
            suma += m["Cantidad"]
    texto = consultar_materiales(material="pernos", **argumentos)["texto"]
    assert (f"Perno: {suma}." in texto) if suma else ("no encontré" in texto)

@pytest.mark.parametrize("grupo", ["ot", "mes", "ramal", "estacion", "cuadrilla", "jefe_de_grupo", "falla"])
def test_agrupar_materiales_no_pierde_cantidades(grupo):
    _, materiales = cargar_planillas()
    texto = consultar_materiales(material="riel", agrupar_por=grupo)["texto"]
    por_grupo = [int(linea.split("Riel: ")[1]) for linea in texto.splitlines() if linea.startswith("- ")]
    assert sum(por_grupo) == materiales.loc[materiales["Materiales"] == "Riel", "Cantidad"].sum()

def test_un_solo_km():
    #la OT 4500102 parte en el km 125.5: esta en el km 125 pero no en el 126
    assert "4500102" in consultar_trabajos(km_desde=125, km_hasta=125)["ots"]
    assert "4500102" not in consultar_trabajos(km_desde=126, km_hasta=126)["ots"]
    assert "4500102" in consultar_trabajos(km_desde=125.5, km_hasta=125.5)["ots"]

def test_filtro_que_no_existe():
    r = consultar_trabajos(estacion="Santiago")
    assert "no encontré" in r["texto"] and r["ots"] == []
