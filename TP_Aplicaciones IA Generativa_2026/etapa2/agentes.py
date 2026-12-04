"""Orquestador de la Etapa 2: un único punto de entrada que delega en las áreas.

Estructura distinta de la Etapa 1 (secuencia fija de tres roles): acá un router decide a
qué áreas delegar y qué parte de la pregunta le corresponde a cada una; el código ejecuta
a los especialistas y devuelve su respuesta sin reescribirla. Si ninguna área corresponde,
el rechazo lo decide el código, no el modelo.

main.py solo usa responder(pregunta) -> {"respuesta": str, "detalle": list[dict]}.
"""

import time
from functools import lru_cache

from groq import BadRequestError
from pydantic import BaseModel, Field

from comun import ERRORES_DEL_PROVEEDOR, crear_llm, error_del_proveedor
from marketing import consultar_marketing
from rrhh import consultar_rrhh

AREAS = ("marketing", "rrhh", "supply")
RECHAZO = ("Esa consulta está fuera de mi alcance. Puedo ayudarte con Marketing (piezas de "
           "comunicación), Recursos Humanos (políticas, empleados y renuncias) y Supply chain "
           "(ventas, clima y pronósticos).")

PROMPT_ROUTER = """Sos el orquestador de un asistente interno de Hornero, un e-commerce \
argentino de artículos para el hogar y electro. Tu único trabajo es decidir qué áreas \
responden la consulta y qué parte le corresponde a cada una.

Áreas:
- marketing: generar o guardar piezas de comunicación (posts, emails, mensajes, push) para \
clientes, con la guía de marca.
- rrhh: políticas de RRHH (trabajo híbrido, gastos, capacitación, licencias, beneficios), \
datos de empleados, renuncias y rotación, y simulaciones de renuncias.
- supply: ventas por categoría y región, clima, precio del cobre y pronósticos de ventas.

Para cada área que corresponda, escribí en su campo la parte de la consulta que le toca, \
sin cambiar números ni condiciones. Dejá en null las áreas que no intervienen. Si la \
consulta no pertenece a ninguna área (cultura general, deportes, otro tema), dejá las tres \
en null. Pedir un post sobre un producto es marketing aunque nombre una categoría de \
ventas. No respondas la consulta."""


class Ruta(BaseModel):
    marketing: str | None = Field(None, description="Parte de la consulta para Marketing, o null.")
    rrhh: str | None = Field(None, description="Parte de la consulta para RRHH, o null.")
    supply: str | None = Field(None, description="Parte de la consulta para Supply chain, o null.")


def consultar_supply(pregunta: str) -> dict:
    """Supply chain: usa el especialista cuando existe `supply.py` con `consultar_supply`."""
    try:
        from supply import consultar_supply as especialista
    except ImportError:
        return {"respuesta": "El especialista de Supply chain todavía no está disponible en esta "
                             "versión.", "detalle": []}
    return especialista(pregunta)


ESPECIALISTAS = {"marketing": consultar_marketing, "rrhh": consultar_rrhh, "supply": consultar_supply}
TITULOS = {"marketing": "Marketing", "rrhh": "Recursos Humanos", "supply": "Supply chain"}


@lru_cache(maxsize=1)
def _routers():
    """Dos formas de pedirle a Groq la salida estructurada. Ninguna sirve para todas las
    consultas: con tool calling, si ninguna área corresponde el modelo llama a una tool
    inexistente (HTTP 400 tool_use_failed); con JSON Schema nativo, algunas consultas
    válidas devuelven una generación vacía (HTTP 400 json_validate_failed). Se usa la
    primera y, si Groq rechaza el formato, la segunda."""
    llm = crear_llm()
    return (llm.with_structured_output(Ruta),
            llm.with_structured_output(Ruta, method="json_schema"))


def _decidir_ruta(pregunta: str) -> Ruta:
    mensajes = [("system", PROMPT_ROUTER), ("user", pregunta)]
    principal, respaldo = _routers()
    try:
        return principal.invoke(mensajes)
    except BadRequestError:  # el límite de uso (429) no se reintenta por otro camino
        return respaldo.invoke(mensajes)


def responder(pregunta: str) -> dict:
    inicio = time.perf_counter()
    detalle: list[dict] = []
    try:
        ruta = _decidir_ruta(pregunta)
    except ERRORES_DEL_PROVEEDOR as error:
        return error_del_proveedor(error, "Orquestador")
    tiempos = {"ruta": time.perf_counter() - inicio}
    partes = {area: getattr(ruta, area) for area in AREAS if getattr(ruta, area)}
    detalle.append({"titulo": "Orquestador › ruta",
                    "contenido": "\n".join(f"{TITULOS[a]}: {p}" for a, p in partes.items())
                                 or "Ninguna área corresponde: se rechaza la consulta."})
    if not partes:
        return {"respuesta": RECHAZO, "detalle": _con_tiempos(detalle, tiempos, inicio)}

    respuestas = []
    for area, parte in partes.items():
        desde = time.perf_counter()
        resultado = ESPECIALISTAS[area](parte)
        tiempos[TITULOS[area]] = time.perf_counter() - desde
        respuestas.append((area, resultado["respuesta"]))
        detalle.extend({"titulo": f"{TITULOS[area]} › {p['titulo']}", "contenido": p["contenido"]}
                       for p in resultado["detalle"])
    if len(respuestas) == 1:
        respuesta = respuestas[0][1]
    else:
        respuesta = "\n\n".join(f"**{TITULOS[a]}**\n{r}" for a, r in respuestas)
    return {"respuesta": respuesta, "detalle": _con_tiempos(detalle, tiempos, inicio)}


def _con_tiempos(detalle: list[dict], tiempos: dict, inicio: float) -> list[dict]:
    total = time.perf_counter() - inicio
    lineas = [f"{nombre}: {segundos:.1f} s" for nombre, segundos in tiempos.items()]
    return detalle + [{"titulo": "Tiempo de respuesta",
                       "contenido": "\n".join(lineas + [f"Total: {total:.1f} s"])}]
