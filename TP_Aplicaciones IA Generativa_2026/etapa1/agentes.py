"""Agente estratega de Marketing de Hornero."""

import json
import os
import re
from functools import lru_cache
from pathlib import Path
from typing import Literal, TypedDict

from dotenv import load_dotenv
from groq import APIError, RateLimitError
from langchain.agents import create_agent
from langchain.agents.structured_output import ProviderStrategy
from langchain_groq import ChatGroq
from langgraph.graph import END, START, StateGraph
from pydantic import BaseModel, ConfigDict

from tools import consultar_guia_marca, consultar_historial, guardar_pieza
from validaciones import reglas_formato, validar_formato


PATRON_ENLACE = re.compile(
    r"https?://[^\s<>\[\]()]+|(?<![\w@])(?:[\w-]+\.)+[a-z]{2,}(?:/[^\s<>\[\]()]*)?", re.IGNORECASE)


POLITICA_FUENTES = (
    "FUENTES Y BENEFICIOS\n"
    "La guía define las reglas y los beneficios de segmento; el pedido aporta los detalles de la pieza. "
    "Premium puede comunicar acceso anticipado sin reconfirmarlo; no significa venta exclusiva. "
    "Si el pedido define un beneficio, usalo. Si la guía exige uno y el pedido no lo define, "
    "podés proponer el tipo y porcentaje de un beneficio de una pieza similar del historial aprobado, "
    "por ejemplo un cupón del 10 % para recuperación. Ese antecedente no confirma códigos, vigencia "
    "ni condiciones actuales. Si no hay antecedente pertinente, escribí [beneficio a definir]. "
    "Las preferencias de un segmento y los ejemplos de legales no autorizan ofertas nuevas.\n"
    "DATOS Y MARCADORES\n"
    "No inventes precios, porcentajes, códigos de canje, fechas, enlaces, contactos, condiciones, "
    "garantías ni especificaciones verificables. Respaldalos en las fuentes recibidas, con la excepción "
    "del beneficio de referencia del historial explicada arriba. Omití un dato opcional ausente; "
    "para uno necesario usá [PENDIENTE: dato]. Un cupón no necesita un código inventado: omitilo o "
    "escribí [PENDIENTE: código] si el texto lo requiere. Fechas y enlaces desconocidos llevan marcadores. "
    "Borradores, brief y observaciones del revisor no son fuentes que autoricen datos nuevos. "
    "Esta política también rige en la corrección. Los marcadores no impiden aprobar ni guardar.\n"
    "ALCANCE EDITORIAL\n"
    "Aplicá cada regla recuperada solo cuando corresponda al pedido. Un anuncio puede ir sin beneficio; "
    "un push de categoría no implica una línea nueva. Creá títulos, ideas y hashtags. "
    "Las expresiones publicitarias generales de estilo, comodidad o durabilidad son válidas; "
    "no exijas una ficha técnica para ellas. Respetá las prohibiciones de la guía y distinguí "
    "recomendaciones de requisitos.\n"
    "LEGALES Y CONTACTO\n"
    "Las plantillas legales son condicionales: aplicalas a la promoción ofrecida, sin crear otra. "
    "En email conservá al pie el texto legal aplicable de la guía y marcá los datos desconocidos. "
    "Responder al correo sirve como canal directo sin inventar una dirección. "
    "En WhatsApp los legales van en el único enlace a Bases y condiciones, sin leyenda larga.\n"
)


class _Salida(BaseModel):
    model_config = ConfigDict(extra="forbid")


class BriefEstrategico(_Salida):
    objetivo: str
    enfoque: str
    antecedentes_a_evitar: list[str]


def _llm(*, esfuerzo="low"):
    load_dotenv(Path(__file__).resolve().parents[1] / ".env")
    return ChatGroq(model=os.getenv("HORNERO_MODELO", "openai/gpt-oss-20b"),
                    temperature=0, reasoning_effort=esfuerzo, max_tokens=1024,
                    timeout=45, max_retries=2)


def crear_estratega():
    return create_agent(
        model=_llm(esfuerzo="low"),
        tools=[],
        response_format=ProviderStrategy(BriefEstrategico, strict=True),
        system_prompt=POLITICA_FUENTES + (
            "ROL: ESTRATEGA\n"
            "Prepará un brief breve en español rioplatense con objetivo y enfoque concreto para el pedido. "
            "Usá canal y segmento indicados, la guía recuperada y el historial recibido.\n"
            "MÉTODO\n"
            "Incluí los requisitos aplicables y una idea creativa. Si hace falta un beneficio, "
            "aplicá FUENTES Y BENEFICIOS y distinguí la referencia de sus condiciones desconocidas. "
            "El historial ayuda a variar enfoques; no prohíbe fórmulas de la guía. "
            "En antecedentes_a_evitar citá solo campañas del historial: si está vacío, devolvé []. "
            "No hagas una lista de preguntas al usuario; los datos necesarios ausentes se resuelven con marcadores."
        ),
    )


def preparar_brief(pedido: str, *, canal=None, segmento=None, promocion="ninguna"):
    """Carga la evidencia para los campos del pedido ya identificados."""
    guia = consultar_guia_marca.invoke({
        "situacion": pedido, "canal": canal, "segmento": segmento, "promocion": promocion,
    })
    historial = consultar_historial.invoke({"canal": canal, "segmento": segmento})
    guia_generacion = {k: guia[k] for k in ("obligatorias", "contexto")}
    entrada = {"pedido": pedido, "guia": guia_generacion, "historial": historial,
               "datos_del_pedido": {"canal": canal, "segmento": segmento, "promocion": promocion}}
    resultado = crear_estratega().invoke(
        {"messages": [{"role": "user", "content": json.dumps(entrada, ensure_ascii=False)}]},
        {"recursion_limit": 12},
    )
    estrategia = resultado["structured_response"].model_dump()
    if not historial:
        estrategia["antecedentes_a_evitar"] = []
    return {
        "pedido": pedido,
        "canal": canal,
        "segmento": segmento,
        "promocion": promocion,
        "reglas_aplicables": guia_generacion,
        "legales_revision": guia.get("legales_revision", []),
        "historial": historial,
        "estrategia": estrategia,
    }


class Pedido(_Salida):
    canal: Literal["Instagram", "Email", "WhatsApp", "Push", "LinkedIn"] | None
    segmento: Literal["Nuevos", "Recurrentes", "Premium", "Todos"] | None
    promocion: Literal["descuento", "cuotas", "envío sin cargo", "ninguna"]
    guardar: bool
    es_marketing: bool


class Pieza(_Salida):
    titulo: str
    texto: str


class MensajeWhatsApp(_Salida):
    """Cuerpo creativo; la aplicación incorpora el enlace y los legales del canal."""
    cuerpo: str


class Revision(_Salida):
    comprobacion_datos: list["ComprobacionDato"]
    veredicto: Literal["aprobar", "corregir", "pedir_datos"]
    observacion: str


class ComprobacionDato(_Salida):
    dato: str
    fuente: str
    evidencia: str
    resultado: Literal["respaldado", "referencia_historial", "marcador", "sin_respaldo"]


Revision.model_rebuild()


class Estado(TypedDict, total=False):
    pregunta: str
    pedido: Pedido
    brief: dict
    pieza: Pieza
    revision: Revision
    correcciones: int
    respuesta: str
    detalle: list[dict]


@lru_cache(maxsize=None)
def _agente(esquema, instrucciones):
    return create_agent(
        _llm(esfuerzo="low"),
        tools=[], response_format=ProviderStrategy(esquema, strict=True), system_prompt=instrucciones,
    )


def _consultar(esquema, instrucciones, entrada):
    return _agente(esquema, instrucciones).invoke(
        {"messages": [{"role": "user", "content": json.dumps(entrada, ensure_ascii=False)}]},
        {"recursion_limit": 12},
    )["structured_response"]


def _detalle(estado, titulo, contenido):
    return [*estado.get("detalle", []), {"titulo": titulo, "contenido": contenido}]


def _estratega(estado):
    pregunta = estado["pregunta"]
    pedido = _consultar(
        Pedido,
        "Identificá los datos explícitos de un pedido de contenido de Marketing para Hornero. "
        "Si el pedido dice email, correo o mail, el canal es Email. Si dice Instagram, WhatsApp, "
        "push o LinkedIn, usá ese canal. Usá null solo si el canal o segmento están omitidos. "
        "No deduzcas el segmento por el objetivo: clientes con problemas de entrega no implica "
        "Recurrentes. Si no se menciona Nuevos, Recurrentes, Premium o Todos, segmento es null. "
        "Si se pide recuperar clientes por una entrega, "
        "eso es Marketing. Marcá guardar solo si el usuario lo solicita expresamente. "
        "Sin descuento significa ninguna si no hay otro beneficio.",
        pregunta,
    )
    if not pedido.es_marketing or pedido.canal is None:
        mensaje = ("¿Para qué canal querés la pieza?" if pedido.es_marketing
                   else "Puedo ayudarte a generar piezas de marketing para Hornero.")
        return {"pedido": pedido, "respuesta": mensaje}
    brief = preparar_brief(pregunta, canal=pedido.canal, segmento=pedido.segmento,
                           promocion=pedido.promocion)
    return {"pedido": pedido, "brief": brief, "correcciones": 0,
            "detalle": _detalle(estado, "Estratega · guía e historial",
                                json.dumps(brief["estrategia"], ensure_ascii=False, indent=2))}


def _redactor(estado):
    brief = estado["brief"]
    entrada = {k: brief[k] for k in ("pedido", "reglas_aplicables", "estrategia")}
    entrada["historial"] = brief.get("historial", [])
    entrada["plantillas_legales_condicionales"] = brief.get("legales_revision", [])
    entrada["datos_del_pedido"] = estado["pedido"].model_dump(include={"canal", "segmento", "promocion"})
    entrada["controles_formato"] = reglas_formato(estado["pedido"].canal)
    if estado["correcciones"]:
        entrada.update(borrador=estado["pieza"].model_dump(),
                       observacion=estado["revision"].observacion,
                       comprobacion_datos=[d.model_dump() for d in estado["revision"].comprobacion_datos])
    instrucciones_canal = ""
    if estado["pedido"].canal == "WhatsApp":
        instrucciones_canal = (
            " Para WhatsApp entregá únicamente cuerpo con el mensaje principal. "
            "El código añade el único link y los legales como enlace a bases. No incluyas "
            "links, marcadores de enlaces, botones ni la leyenda legal dentro del cuerpo."
        )
    pieza = _consultar(
        MensajeWhatsApp if estado["pedido"].canal == "WhatsApp" else Pieza,
        POLITICA_FUENTES +
        "ROL: REDACTOR\n"
        "Escribí título y texto completos, útiles y con personalidad, en voseo. "
        "La guía y el pedido mandan; el brief orienta.\n"
        "REDACCIÓN\n"
        "Aplicá FUENTES Y BENEFICIOS antes de elegir una oferta. Redactá con los hechos respaldados "
        "y usá marcadores para los datos necesarios ausentes. Cumplí controles_formato; "
        "los emojis son opcionales y el largo ideal es una recomendación. "
        "En email titulo es el asunto; representá el botón como [Botón: texto].\n"
        "CORRECCIÓN\n"
        "Resolvé todos los ajustes juntos usando las fuentes originales. "
        "La comprobacion_datos del revisor señala datos a contrastar, no autoriza valores nuevos. "
        "Quitá invenciones o reemplazalas por marcadores. Conservá lo que ya cumple. "
        "Entregá siempre la pieza completa, también cuando tenga datos pendientes." + instrucciones_canal,
        entrada,
    )
    if estado["pedido"].canal == "WhatsApp":
        pieza = Pieza(titulo="", texto=pieza.cuerpo)
        fuentes = brief["pedido"] + " " + json.dumps(brief["reglas_aplicables"], ensure_ascii=False)
        conocidos = [m.group().rstrip(".,;!?\"'") for m in PATRON_ENLACE.finditer(fuentes)]
        es_promocion = estado["pedido"].promocion != "ninguna"
        dato = "enlace a bases" if es_promocion else "enlace"
        enlace = conocidos[0] if conocidos else f"[PENDIENTE: {dato}]"
        # El enlace es dato, no copy: se usa uno provisto, nunca uno generado por el LLM.
        cuerpo = PATRON_ENLACE.sub("", pieza.texto)
        cuerpo = re.sub(r"\[PENDIENTE:[^\]]*(?:link|enlace|url)[^\]]*\]", "", cuerpo, flags=re.IGNORECASE)
        cuerpo = re.sub(r"\[(?:link|enlace|url)\]", "", cuerpo, flags=re.IGNORECASE)
        cuerpo = re.sub(
            r"\s*(?:Aprovech[aá] el link|M[aá]s info y compra|M[aá]s informaci[oó]n|"
            r"Consult[aá] (?:las )?bases y condiciones|Bases(?: y condiciones)?|CTA)\s*:.*$",
            "", cuerpo, flags=re.IGNORECASE | re.DOTALL)
        etiqueta = "Bases y condiciones" if es_promocion else "Más información"
        pieza = Pieza(titulo="", texto=f"{cuerpo.strip()}\n{etiqueta}: {enlace}")
    return {"pieza": pieza, "detalle": _detalle(estado, "Redactor", f"{pieza.titulo}\n{pieza.texto}")}


def _revisor(estado):
    brief, pedido, pieza = estado["brief"], estado["pedido"], estado["pieza"]
    formato = validar_formato(pedido.canal, pieza.titulo, pieza.texto)
    editorial = _consultar(
        Revision,
        POLITICA_FUENTES +
        "ROL: REVISOR\n"
        "Evaluá la pieza mediante estos dos pasos, en orden.\n"
        "1. COMPROBACIÓN DE DATOS\n"
        "Completá comprobacion_datos con cada beneficio, porcentaje, importe, código, fecha, enlace, "
        "contacto y condición concreta presente en la pieza; agrupá condiciones que compartan fuente. "
        "Para cada dato indicá fuente identificable y una cita breve literal en evidencia. "
        "Marcá respaldado si el pedido o la guía lo autoriza; referencia_historial si el tipo y porcentaje "
        "del beneficio provienen de una pieza similar aprobada. Esa referencia no autoriza copiar códigos "
        "ni vigencias como actuales. Marcá sin_respaldo si no encontrás evidencia; no inventes citas. "
        "Un marcador se registra como marcador con evidencia vacía, sin tratarlo como dato inventado. "
        "Si no hay datos de estas clases, la lista queda vacía. "
        "Si hay datos sin respaldo, usá corregir e indicá quitarlos o reemplazarlos por marcadores. "
        "Revisá también datos introducidos en la segunda redacción.\n"
        "2. REVISIÓN EDITORIAL\n"
        "Comprobá requisitos aplicables de guía y pedido. Si falta un beneficio exigido, pedí uno "
        "según FUENTES Y BENEFICIOS; no propongas valores sin fuente. "
        "Python proporciona errores_formato: no recalcules largos, hashtags ni emojis. "
        "No bloquees por recomendaciones, expresiones publicitarias generales ni voseo correcto. "
        "No afirmes que falta algo presente: titulo es el asunto y [Botón: texto] representa un botón. "
        "El historial permite variar enfoques sin prohibir fórmulas de empatía recomendadas.\n"
        "VEREDICTO\n"
        "Consolidá ajustes reales en observacion, breve y con la regla aplicable. "
        "Aprobá si cumple, incluidos los marcadores de datos no proporcionados. "
        "No uses pedir_datos para confirmar invenciones: corregilas con omisión o marcadores.",
        {"pedido": brief["pedido"], "datos_del_pedido": pedido.model_dump(include={"canal", "segmento", "promocion"}),
         "reglas": brief["reglas_aplicables"],
         "legales_revision": brief.get("legales_revision", []),
        "antecedentes": brief["historial"], "estrategia": brief.get("estrategia", {}),
         "pieza": pieza.model_dump(),
         "errores_formato": formato},
    )
    observaciones = [f"- Formato: {error}" for error in formato]
    if editorial.veredicto != "aprobar" and editorial.observacion.strip():
        observaciones.append(editorial.observacion)
    veredicto = editorial.veredicto
    if formato and veredicto == "aprobar":
        veredicto = "corregir"
    revision = Revision(veredicto=veredicto,
                        comprobacion_datos=editorial.comprobacion_datos,
                        observacion="\n".join(observaciones) or "Sin observaciones de formato ni editoriales.")
    return {"revision": revision,
            "detalle": _detalle(estado, f"Revisor · {revision.veredicto}",
                                json.dumps(revision.model_dump(), ensure_ascii=False, indent=2))}


def _terminar(estado):
    revision, pieza, pedido = estado["revision"], estado["pieza"], estado["pedido"]
    respuesta = f"**{pieza.titulo}**\n\n{pieza.texto}" if pieza.titulo.strip() else pieza.texto
    if revision.veredicto != "aprobar":
        return {"respuesta": f"**Borrador para revisar o completar**\n\n{respuesta}\n\n{revision.observacion}"}
    if pedido.guardar:
        resultado = guardar_pieza.invoke({"canal": pedido.canal, "segmento": pedido.segmento or "Todos",
                                         **pieza.model_dump()})
        respuesta = f"{respuesta}\n\n{resultado}"
        return {"respuesta": respuesta, "detalle": _detalle(estado, "Historial", resultado)}
    return {"respuesta": respuesta}


def _contar_correccion(estado):
    return {"correcciones": estado["correcciones"] + 1}


@lru_cache(maxsize=1)
def _grafo():
    grafo = StateGraph(Estado)
    for nodo in (_estratega, _redactor, _revisor, _contar_correccion, _terminar):
        grafo.add_node(nodo.__name__, nodo)
    grafo.add_edge(START, "_estratega")
    grafo.add_conditional_edges("_estratega", lambda e: END if "respuesta" in e else "_redactor",
                               [END, "_redactor"])
    grafo.add_edge("_redactor", "_revisor")
    grafo.add_conditional_edges(
        "_revisor",
        lambda e: "_contar_correccion" if e["revision"].veredicto != "aprobar" and not e["correcciones"]
        else "_terminar",
        ["_contar_correccion", "_terminar"],
    )
    grafo.add_edge("_contar_correccion", "_redactor")
    grafo.add_edge("_terminar", END)
    return grafo.compile()


def responder(pregunta: str) -> dict:
    try:
        estado = _grafo().invoke({"pregunta": pregunta})
    except RateLimitError:
        return {"respuesta": "Groq alcanzó su límite temporal. Probá de nuevo más tarde.", "detalle": []}
    except APIError:
        return {"respuesta": "Groq no pudo completar el pedido. Probá de nuevo.", "detalle": []}
    return {"respuesta": estado["respuesta"], "detalle": estado.get("detalle", [])}
