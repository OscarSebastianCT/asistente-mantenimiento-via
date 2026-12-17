from pydantic import BaseModel, ConfigDict, Field

#Consulta al agente: pregunta
class Consulta(BaseModel):
    #Limpieza automática: quita espacios al inicio y final
    model_config = ConfigDict(str_strip_whitespace=True)
    pregunta: str = Field(
        min_length=3,
        max_length=300,
        description="Pregunta del usuario en lenguaje natural.",
        examples=["¿Cuántos tirafondos se usaron en noviembre de 2026?"]
    )
    conversacion_id: str | None = Field(
        default=None,
        pattern=r"^[A-Za-z0-9-]{1,40}$",
        description="Opcional: con el mismo id, el agente recuerda las preguntas anteriores",
        examples=[None]
    )

#Consulta al manual: pregunta, k
class ConsultaManual(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True)
    pregunta: str = Field(
        min_length=3,
        max_length=300,
        description="Pregunta sobre el uso de los formularios.",
        examples=["¿Qué pasa con los formularios llenados sin señal?"]
    )
    k: int | None = Field (
        default=None,
        description="Cantidad de chunks a recuperar (opcional: por defecto usa la configuración)",
        ge=1, #gt = 0
        le=8 #lt = 9
    )

#Cita: numero, fuente
class Cita(BaseModel):
    numero: int = Field(description="Número que aparece entre corchetes de la respuesta. EJ: [1]")
    fuente: str = Field(description="Archivo del corpus de donde salió el fragmento")
    fragmento: str = Field(description="Extracto de chunk recuperado")

#Metricas: latencia, tokens y costo
class Metricas(BaseModel):
    tiempo_ms: dict[str, float] | None = Field(default=None, description="Latencia por etapa")
    tiempo_total_ms: float
    tokens: dict[str, int] | None = Field(default=None, description="Tokens de entrada, salida y totales")
    costo_estimado_usd: float | None = None
    chunks_descartados: int | None = Field(default=None, description="Chunks que no se utilizan por seguridad")
    version_prompt: str

#Respuesta del agente
class Respuesta(BaseModel):
    respuesta: str
    ots: list[str] = Field(description="Órdenes de trabajo de donde sale la respuesta")
    herramienta: str | None = Field(default=None, description="Herramienta que eligió el agente")
    fuentes: list[str] = Field(default=[], description="Documentos usados, si la pregunta era sobre el manual")
    citas: list[Cita] = Field(default=[], description="Documento y extracto de cada número entre corchetes")
    metricas: Metricas | None = None

#Respuesta del RAG
class RespuestaManual(BaseModel):
    respuesta: str
    fuentes: list[str]
    citas: list[Cita] = []
    metricas: Metricas | None = None
