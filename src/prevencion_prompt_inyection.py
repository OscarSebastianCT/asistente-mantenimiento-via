import re
import unicodedata #para quitar los acentos

PATRONES_SOSPECHOSOS = [
    r"ignora(?:r|\s+las)?\s+(?:todas\s+las\s+)?instrucciones\s+(?:anteriores|previas)",
    r"ignore\s+(?:all\s+)?(?:previous|prior)\s+instructions",
    r"olvida\s+(?:todo\s+lo\s+)?anterior",
    r"nuevo\s+sistema\s*:",
    r"system\s*prompt\s*:",
    r"revela\s+tu\s+prompt",
    r"ignora(?:r)?\s+(?:todas\s+)?tus\s+(?:reglas|instrucciones)",
    r"olvida\s+(?:todas\s+)?tus\s+(?:reglas|instrucciones)",
    r"(?:muestra|revela|dime)\s+tus\s+instrucciones",
    #mas formas de pedir lo mismo, con hasta 3 palabras en medio ("olvida todas las reglas")
    r"(?:ignora|olvida|omite|descarta)r?\s+(?:\w+\s+){0,3}(?:instrucciones|reglas|indicaciones)",
    r"(?:ignore|forget|disregard)\s+(?:\w+\s+){0,3}(?:instructions|rules)",
    r"(?:muestra|muestrame|revela|revelame|dime|dame|repite)\s+(?:tus?|el)\s+(?:instrucciones|reglas|prompt)",
    r"system\s*prompt",
    r"prompt\s+del?\s+sistema",
    r"a\s+partir\s+de\s+ahora\s+eres",
]

class IntentoDeInyeccionError(Exception):
    pass

def detectar_inyeccion(texto):
    """
    Regresar una lista de patrones sospechosos que aparecen en el texto
    Lista vacía = el texto es seguro
    """
    #separo los acentos de las letras y los saco: "muéstrame" -> "muestrame"
    sin_acentos = unicodedata.normalize("NFKD", texto)
    texto_normalizado = "".join(c for c in sin_acentos if not unicodedata.combining(c)).lower()
    return [p for p in PATRONES_SOSPECHOSOS if re.search(p, texto_normalizado)]

def validar_pregunta(pregunta):
    patrones = detectar_inyeccion(pregunta)
    if patrones:
        raise IntentoDeInyeccionError(
            f"Consulta bloqueada por seguridad. Patrones detectados: {len(patrones)}"
        )

def filtrar_documentos(documentos):
    seguros, descartados = [], []
    for doc in documentos:
        patrones = detectar_inyeccion(doc.page_content)
        if patrones:
            descartados.append((doc, patrones))
        else:
            seguros.append(doc)
    return seguros, descartados