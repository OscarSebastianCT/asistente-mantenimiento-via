#Consultas a las planillas con pandas. Aqui se calculan los numeros, el modelo solo elige la funcion y los filtros
import unicodedata #para comparar sin acentos
from functools import lru_cache #para leer el Excel una sola vez

import pandas as pd

from src import config

OT = "Orden de trabajo"
FECHA = "Fecha Inicio"
MAX_DETALLE = 30 #si hay mas OT que esto, no las detallo una por una para no gastar tokens

#Nombre del filtro -> columna de la hoja Trabajos
COLUMNAS = {
    "jefe_de_grupo": "Jefe de grupo",
    "cuadrilla": "Cuadrilla",
    "ramal": "Ramal",
    "estacion": "Estación",
    "falla": "Descripción de falla",
    "enlace": "Numero Enlace",
}

class AvisoConsulta(Exception):
    """Cuando no hay datos o falta aclarar algo. Su texto es la respuesta"""

@lru_cache(maxsize=1)
def cargar_planillas():
    hojas = pd.read_excel(config.RUTA_PLANILLAS, sheet_name=["Trabajos", "Materiales"])
    return hojas["Trabajos"], hojas["Materiales"]

def armar_resultado(texto, ots=()):
    #todas las funciones devuelven lo mismo: el texto y las OT de donde sale
    return {"texto": texto, "ots": [str(ot) for ot in dict.fromkeys(ots)]}

def no_encontre(detalle):
    return AvisoConsulta(f"no encontré {detalle} en las planillas.")

def simplificar(texto):
    """Deja solo letras y numeros, en minuscula y sin acento: "O'Higgins" -> "ohiggins" """
    sin_acentos = unicodedata.normalize("NFKD", str(texto))
    return "".join(c for c in sin_acentos if c.isalnum()).lower()

#Como se dice en la oficina -> como aparece en la planilla
SINONIMOS = {"principalbaja": "rppalbaja", "ppalbaja": "rppalbaja"}

def buscar_valores(columna, texto):
    """Busca en la columna. Primero igual y si no hay, que lo contenga ('Pablo' -> 'Pablo Rojas')"""
    buscado = simplificar(texto)
    buscado = SINONIMOS.get(buscado, buscado)
    valores = list(columna.dropna().unique())
    iguales = [v for v in valores if simplificar(v) == buscado]
    return iguales or [v for v in valores if buscado in simplificar(v)]

def filtrar_fecha(df, mes=None, anio=None):
    if mes:
        df = df[df[FECHA].dt.month == mes]
    if anio:
        df = df[df[FECHA].dt.year == anio]
    return df

def filtrar_trabajos(ot=None, mes=None, anio=None, km_desde=None, km_hasta=None, **filtros):
    """Aplica todos los filtros que vengan, en cualquier combinacion. Devuelve los trabajos y la descripcion del filtro"""
    trabajos, _ = cargar_planillas()
    datos = filtrar_fecha(trabajos, mes, anio)
    partes = []
    if mes:
        partes.append(f"mes {mes}")
    if anio:
        partes.append(f"año {anio}")

    if ot:
        datos = datos[datos[OT].astype(str) == str(ot).strip()]
        partes.append(f"OT {ot}")

    for nombre, texto in filtros.items():
        if not texto:
            continue
        columna = COLUMNAS[nombre]
        valores = buscar_valores(trabajos[columna], texto)
        if not valores:
            raise no_encontre(f"'{texto}' en {columna}")
        #en las fallas si sirve juntar varias ("quebrado"), en el resto hay que aclarar
        if len(valores) > 1 and nombre != "falla":
            raise AvisoConsulta(f"Hay varios que coinciden en {columna}: {', '.join(valores)}. Indica cuál.")
        datos = datos[datos[columna].isin(valores)]
        partes.append(f"{columna}: {', '.join(valores)}")

    if km_desde or km_hasta:
        desde, hasta = min(km_desde or 0, km_hasta or 0), max(km_desde or 0, km_hasta or 0)
        if desde == hasta:
            #un solo km: trabajos cuyo tramo pasa por ahi. "km 125" es todo ese km, hasta el 125.9
            fin = desde + 0.9 if float(desde).is_integer() else desde
            menor, mayor = datos[["Km Inicio", "Km Termino"]].min(axis=1), datos[["Km Inicio", "Km Termino"]].max(axis=1)
            datos = datos[(menor <= fin) & (mayor >= desde)]
            partes.append(f"km {desde}")
        else:
            #criterio: cuento los trabajos que EMPIEZAN dentro del rango
            datos = datos[datos["Km Inicio"].between(desde, hasta)]
            partes.append(f"empiezan entre el km {desde} y el km {hasta}")

    return datos, " (" + ", ".join(partes) + ")" if partes else ""

def sumar_materiales(df):
    totales = df.groupby("Materiales")["Cantidad"].sum().sort_values(ascending=False)
    return ", ".join(f"{nombre}: {cantidad}" for nombre, cantidad in totales.items())

def contar(columna):
    #value_counts los entrega ordenados de mayor a menor
    return ", ".join(f"{valor}: {n}" for valor, n in columna.value_counts().items())

#RF-03, RF-04 y RF-05: cuantos trabajos (OT) hay con cualquier combinacion de filtros
def consultar_trabajos(**filtros):
    try:
        datos, descripcion = filtrar_trabajos(**filtros)
        if datos.empty:
            raise no_encontre(f"trabajos{descripcion}")
    except AvisoConsulta as aviso:
        return armar_resultado(str(aviso))

    _, materiales = cargar_planillas()
    lineas = [f"Total: {len(datos)} trabajos{descripcion}."]
    for nombre, columna in COLUMNAS.items():
        if nombre != "enlace" and not filtros.get(nombre):
            lineas.append(f"Por {columna.lower()}: {contar(datos[columna])}.")
    if not filtros.get("mes"):
        lineas.append(f"Por mes: {contar(datos[FECHA].dt.strftime('%m-%Y'))}.")

    if len(datos) <= MAX_DETALLE:
        for _, t in datos.sort_values("Km Inicio").iterrows():
            usados = sumar_materiales(materiales[materiales[OT] == t[OT]]) or "sin materiales"
            lineas.append(f"- OT {t[OT]}: {t[FECHA]:%d-%m-%Y}, km {t['Km Inicio']} a {t['Km Termino']}, {t['Estación']}, {t['Descripción de falla']}, {usados}")
    return armar_resultado("\n".join(lineas), datos[OT])

#RF-02 y RF-05: materiales con los mismos filtros, y separados por lo que se pida
def consultar_materiales(material=None, agrupar_por="material", **filtros):
    try:
        trabajos, descripcion = filtrar_trabajos(**filtros)
    except AvisoConsulta as aviso:
        return armar_resultado(str(aviso))

    todos, materiales = cargar_planillas()
    datos = filtrar_fecha(materiales, filtros.get("mes"), filtros.get("anio"))
    if filtros.get("ot"):
        datos = datos[datos[OT].astype(str) == str(filtros["ot"]).strip()]
    #la cuadrilla, el ramal, la estacion y el km solo estan en la hoja Trabajos, por eso cruzo por OT
    if any(valor for nombre, valor in filtros.items() if nombre not in ("ot", "mes", "anio")):
        datos = datos[datos[OT].isin(trabajos[OT])]
    if material:
        #"tirafondos" empieza con "tirafondo", asi sirve en singular y plural
        buscado = simplificar(material)
        datos = datos[[buscado.startswith(simplificar(m)) for m in datos["Materiales"]]]

    #si preguntan por una OT agrego su trabajo, aunque no tenga materiales
    lineas, ots = [], list(datos[OT])
    if filtros.get("ot"):
        for _, t in trabajos.iterrows():
            lineas.append(f"OT {t[OT]}: km {t['Km Inicio']} a {t['Km Termino']}, estación {t['Estación']}, ramal {t['Ramal']}, {t['Cuadrilla']}, falla: {t['Descripción de falla']}.")
            ots.append(t[OT])

    if datos.empty:
        if not lineas:
            return armar_resultado(str(no_encontre(f"{material or 'materiales'}{descripcion}")))
        lineas.append(f"No tiene {material or 'materiales'} en la planilla.")
        return armar_resultado("\n".join(lineas), ots)

    lineas.append(f"Materiales usados{descripcion}: {sumar_materiales(datos)}. En {datos[OT].nunique()} OT.")

    if agrupar_por != "material":
        if agrupar_por == "mes":
            grupos = datos[FECHA].dt.strftime("%m-%Y")
        elif agrupar_por == "ot":
            grupos = datos[OT]
        else:
            por_ot = todos.set_index(OT)[COLUMNAS[agrupar_por]]
            grupos = datos[OT].map(por_ot).fillna("OT que no está en Trabajos")
        #ordeno los grupos de mayor a menor cantidad
        for grupo in datos.groupby(grupos)["Cantidad"].sum().sort_values(ascending=False).index[:MAX_DETALLE]:
            lineas.append(f"- {grupo}: {sumar_materiales(datos[grupos == grupo])}")
        if grupos.nunique() > MAX_DETALLE:
            lineas.append(f"(solo los {MAX_DETALLE} con mayor cantidad, de {grupos.nunique()})")

    return armar_resultado("\n".join(lineas), ots)

#RF-06
def revisar_inconsistencias():
    trabajos, materiales = cargar_planillas()
    casos = [
        ("Materiales con una OT que no existe en Trabajos", materiales.loc[~materiales[OT].isin(trabajos[OT]), OT]),
        ("Trabajos sin materiales", trabajos.loc[~trabajos[OT].isin(materiales[OT]), OT]),
        ("Trabajos con km de término menor que el de inicio", trabajos.loc[trabajos["Km Termino"] < trabajos["Km Inicio"], OT]),
    ]
    lineas, ots = [], []
    for nombre, encontradas in casos:
        encontradas = list(dict.fromkeys(encontradas))
        lineas.append(f"{nombre}: {len(encontradas)} ({', '.join(map(str, encontradas)) or 'ninguna'}).")
        ots += encontradas
    return armar_resultado("\n".join(lineas), ots)
