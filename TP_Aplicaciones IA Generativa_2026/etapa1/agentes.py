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

from tools import consultar_guia_marca, consultar_historial, guardar_pieza, seleccionar_legales
from validaciones import reglas_formato, validar_formato
from evidencia import catalogar_fuentes, comprobar_citas, comprobar_contacto


PATRON_ENLACE = re.compile(
    r"https?://[^\s<>\[\]()]+|(?<![\w@])(?:[\w-]+\.)+[a-z]{2,}(?:/[^\s<>\[\]()]*)?", re.IGNORECASE)


POLITICA_FUENTES = (
    "FUENTES Y BENEFICIOS\n"
    "La guía define las reglas y los beneficios de segmento; el pedido aporta los detalles de la pieza. "
    "Premium puede comunicar acceso anticipado sin reconfirmarlo; no significa venta exclusiva. "
    "Si el pedido define un beneficio, usalo. El historial no habilita beneficios ni promociones nuevas. "
    "Si la guía exige un beneficio y el pedido no lo define, escribí [beneficio a definir]. "
    "Las preferencias de un segmento y los ejemplos de legales no autorizan ofertas nuevas.\n"
    "DATOS Y MARCADORES\n"
    "No inventes precios, porcentajes, códigos de canje, fechas, enlaces, contactos, condiciones, "
    "garantías ni especificaciones verificables. Respaldalos en las fuentes recibidas. "
    "Omití un dato opcional ausente; "
    "para uno necesario usá [PENDIENTE: dato]. Un cupón no necesita un código inventado: omitilo o "
    "escribí [PENDIENTE: código] si el texto lo requiere. Fechas y enlaces desconocidos llevan marcadores. "
    "Borradores, brief y observaciones del revisor no son fuentes que autoricen datos nuevos. "
    "Esta política también rige en la corrección. Un marcador bien usado no es un dato inventado "
    "ni un motivo para desaprobar por sí solo.\n"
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


class ErrorProveedorPorEtapa(Exception):
    """Error de proveedor con la fase que lo produjo, sin retener prompts ni respuestas."""

    def __init__(self, etapa, error):
        super().__init__(etapa)
        self.etapa = etapa
        self.error = error


def _llamar_con_etapa(etapa, operacion):
    try:
        return operacion()
    except APIError as error:
        raise ErrorProveedorPorEtapa(etapa, error) from error


def _diagnostico_proveedor(etapa, error):
    """Devuelve solo metadatos seguros; nunca mensaje, cuerpo, prompts ni credenciales."""
    cuerpo = getattr(error, "body", None)
    datos = cuerpo.get("error", cuerpo) if isinstance(cuerpo, dict) else {}
    diagnostico = {
        "etapa": etapa,
        "tipo": type(error).__name__,
        "status_http": getattr(error, "status_code", None),
    }
    for clave in ("code", "type", "param"):
        valor = datos.get(clave) if isinstance(datos, dict) else None
        if valor is None and clave == "code":
            valor = getattr(error, "code", None)
        if isinstance(valor, (str, int, float, bool)):
            diagnostico[clave] = valor
    return diagnostico


class BeneficioElegido(_Salida):
    descripcion: str
    valor: str | None
    promociones: list[Literal["descuento", "cuotas", "envío sin cargo"]]
    origen: Literal["pedido", "guia", "pendiente", "ninguno"]
    referencia: str
    evidencia: str
    datos_pendientes: list[str]


class ContextoMarketing(_Salida):
    pedido_original: str
    datos_del_pedido: dict
    hechos_explicitos: list[dict]
    guia: dict
    antecedentes_a_evitar: list[str]
    decision: dict
    legales_aplicables: list[str]
    fuentes: dict


class BriefEstrategico(_Salida):
    objetivo: str
    enfoque: str
    antecedentes_a_evitar: list[str]
    beneficio_elegido: BeneficioElegido
    requiere_contacto_directo: bool


def _llm(*, esfuerzo="medium", max_salida=1024):
    load_dotenv(Path(__file__).resolve().parents[1] / ".env")
    return ChatGroq(model=os.getenv("HORNERO_MODELO", "openai/gpt-oss-120b"),
                    temperature=0, reasoning_effort=esfuerzo, max_tokens=max_salida,
                    timeout=45, max_retries=2)


def crear_estratega():
    return create_agent(
        model=_llm(esfuerzo="medium", max_salida=2048),
        tools=[],
        response_format=ProviderStrategy(BriefEstrategico, strict=True),
        system_prompt=POLITICA_FUENTES + (
            "ROL: ESTRATEGA\n"
            "Prepará un brief breve en español rioplatense con objetivo y enfoque concreto para el pedido. "
            "Usá canal y segmento indicados, la guía recuperada y el historial recibido.\n"
            "MÉTODO\n"
            "Incluí los requisitos aplicables y una idea creativa. Si hace falta un beneficio, "
            "aplicá FUENTES Y BENEFICIOS: usá solo un beneficio respaldado por pedido o guía. "
            "Registrá la decisión en beneficio_elegido: descripción, valor respaldado o null, "
            "origen, referencia identificable, cita literal y datos pendientes. "
            "El historial no aporta beneficios elegibles ni autoriza porcentajes. "
            "La vigencia_actual del pedido es independiente: si es null, anotá vigencia en "
            "datos_pendientes cuando la promoción requiera fechas; nunca copies las del historial. "
            "Marcá requiere_contacto_directo cuando la guía lo exija para la situación, "
            "por ejemplo recuperación de detractores (sección 8). "
            "promociones enumera solo descuento, cuotas o envío sin cargo efectivamente elegidos; "
            "puede incluir más de uno si el pedido los combina. Para beneficios de segmento sin esas "
            "promociones, la lista es []. Si no hace falta beneficio, origen es ninguno y la lista es []; "
            "si es indispensable pero no está definido, origen es pendiente y usás [beneficio a definir]. "
            "promocion_solicitada describe lo explícito en el pedido. Si la guía exige un beneficio "
            "que no fue definido ni respaldado, usá [beneficio a definir]. "
            "El historial ayuda a variar enfoques; no prohíbe fórmulas de la guía. "
            "En antecedentes_a_evitar citá solo campañas del historial: si está vacío, devolvé []. "
            "No hagas una lista de preguntas al usuario; los datos necesarios ausentes se resuelven con marcadores."
        ),
    )


def preparar_brief(pedido: str, *, canal=None, segmento=None, promocion="ninguna", vigencia=None):
    """Carga la evidencia para los campos del pedido ya identificados."""
    guia = consultar_guia_marca.invoke({
        "situacion": pedido, "canal": canal, "segmento": segmento, "promocion": promocion,
    })
    historial = consultar_historial.invoke({"canal": canal, "segmento": segmento})
    guia_generacion = {k: guia[k] for k in ("obligatorias", "contexto")}
    entrada = {"pedido": pedido, "guia": guia_generacion, "historial": historial,
               "datos_del_pedido": {"canal": canal, "segmento": segmento,
                                    "promocion_solicitada": promocion, "vigencia_actual": vigencia}}
    resultado = crear_estratega().invoke(
        {"messages": [{"role": "user", "content": json.dumps(entrada, ensure_ascii=False)}]},
        {"recursion_limit": 12},
    )
    estrategia = resultado["structured_response"].model_dump()
    if not historial:
        estrategia["antecedentes_a_evitar"] = []
    beneficio = estrategia["beneficio_elegido"]
    legales = seleccionar_legales(guia.get("legales_revision", []), beneficio["promociones"])
    if beneficio["origen"] == "pendiente" and guia.get("legales_revision"):
        legales = ["[PENDIENTE: legales aplicables al beneficio a definir]"]
    # Los roles siguientes reciben solo los legales de la decisión, no el catálogo completo.
    guia_generacion["obligatorias"] = [
        regla for regla in guia_generacion["obligatorias"]
        if not regla.startswith("Promociones y legales obligatorios —")]
    return {
        "pedido": pedido,
        "canal": canal,
        "segmento": segmento,
        "promocion": promocion,
        "reglas_aplicables": guia_generacion,
        "beneficio_elegido": beneficio,
        "requiere_contacto_directo": estrategia["requiere_contacto_directo"],
        "legales_revision": legales,
        "historial": historial,
        "estrategia": estrategia,
    }


class Pedido(_Salida):
    canal: Literal["Instagram", "Email", "WhatsApp", "Push", "LinkedIn"] | None
    segmento: Literal["Nuevos", "Recurrentes", "Premium", "Todos"] | None
    promocion: Literal["descuento", "cuotas", "envío sin cargo", "ninguna"]
    beneficio_explicito: str | None
    vigencia: str | None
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
    contacto_directo: str | None
    veredicto: Literal["aprobar", "corregir", "pedir_datos"]
    observacion: str


class ComprobacionDato(_Salida):
    dato: str
    aspecto: Literal["beneficio", "vigencia", "codigo", "contacto", "condicion", "especificacion"]
    fuente_id: str
    evidencia: str
    resultado: Literal["respaldado", "marcador", "sin_respaldo"]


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
    contexto: ContextoMarketing


@lru_cache(maxsize=None)
def _agente(esquema, instrucciones):
    max_salida = 4096 if esquema in (Pieza, MensajeWhatsApp) else 3072 if esquema is Revision else 1024
    return create_agent(
        _llm(esfuerzo="medium", max_salida=max_salida),
        tools=[], response_format=ProviderStrategy(esquema, strict=True), system_prompt=instrucciones,
    )


def _consultar(esquema, instrucciones, entrada):
    return _agente(esquema, instrucciones).invoke(
        {"messages": [{"role": "user", "content": json.dumps(entrada, ensure_ascii=False)}]},
        {"recursion_limit": 12},
    )["structured_response"]


def _detalle(estado, titulo, contenido):
    return [*estado.get("detalle", []), {"titulo": titulo, "contenido": contenido}]


def _datos_del_pedido(pedido):
    return {"canal": pedido.canal, "segmento": pedido.segmento,
            "promocion_solicitada": pedido.promocion,
            "vigencia_actual": pedido.vigencia}


def _crear_contexto(brief, pedido):
    """Conserva una copia canónica de cada fuente y decisión; roles reciben proyecciones."""
    datos = _datos_del_pedido(pedido)
    # El historial orienta la variedad, pero no autoriza afirmaciones del borrador.
    fuentes = catalogar_fuentes(brief)
    hechos = []
    if pedido.beneficio_explicito:
        fuente_id = next(identificador for identificador, fuente in fuentes.items()
                         if fuente["tipo"] == "pedido")
        hechos.append({"dato": pedido.beneficio_explicito, "fuente_id": fuente_id,
                       "evidencia": brief["pedido"]})
    decision = {
        "beneficio_elegido": brief.get("beneficio_elegido", {
            "descripcion": "Sin beneficio", "valor": None, "promociones": [],
            "origen": "ninguno", "referencia": "", "evidencia": "",
            "datos_pendientes": [],
        }),
        "requiere_contacto_directo": brief.get("requiere_contacto_directo", False),
    }
    antecedentes_a_evitar = brief.get("estrategia", {}).get("antecedentes_a_evitar", [])
    return ContextoMarketing(
        pedido_original=brief["pedido"], datos_del_pedido=datos,
        hechos_explicitos=hechos, guia=brief["reglas_aplicables"],
        antecedentes_a_evitar=antecedentes_a_evitar, decision=decision,
        legales_aplicables=brief.get("legales_revision", []), fuentes=fuentes)


def _proyeccion(contexto, rol):
    """Proyección mínima de contexto para una llamada; evita reenviar fuentes por duplicado."""
    if rol == "redactor":
        return {
            "pedido_original": contexto.pedido_original,
            "datos_del_pedido": contexto.datos_del_pedido,
            "hechos_explicitos": contexto.hechos_explicitos,
            "guia": contexto.guia,
            "decision": contexto.decision,
            "legales_aplicables": contexto.legales_aplicables,
            "antecedentes_a_evitar": contexto.antecedentes_a_evitar,
        }
    if rol == "revisor":
        return {
            "datos_del_pedido": contexto.datos_del_pedido,
            "hechos_explicitos": contexto.hechos_explicitos,
            "decision": contexto.decision,
            "fuentes": contexto.fuentes,
        }
    raise ValueError(f"Rol de contexto desconocido: {rol}")


def _estratega(estado):
    pregunta = estado["pregunta"]
    pedido = _llamar_con_etapa("Clasificador", lambda: _consultar(
        Pedido,
        "Identificá los datos explícitos de un pedido de contenido de Marketing para Hornero. "
        "Si el pedido dice email, correo o mail, el canal es Email. Si dice Instagram, WhatsApp, "
        "push o LinkedIn, usá ese canal. Usá null solo si el canal o segmento están omitidos. "
        "No deduzcas el segmento por el objetivo: clientes con problemas de entrega no implica "
        "Recurrentes. Si no se menciona Nuevos, Recurrentes, Premium o Todos, segmento es null. "
        "Si se pide recuperar clientes por una entrega, "
        "eso es Marketing. Marcá guardar solo si el usuario lo solicita expresamente. "
        "Sin descuento significa ninguna si no hay otro beneficio. "
        "Extraé beneficio_explicito con el dato del pedido sin resumirlo ni cambiar su valor. "
        "vigencia copia solo fechas o duración explícitas de la promoción en este pedido; "
        "si no se indican, es null. No uses historial ni fecha del sistema para completarla.",
        pregunta,
    ))
    if not pedido.es_marketing or pedido.canal is None:
        mensaje = ("¿Para qué canal querés la pieza?" if pedido.es_marketing
                   else "Puedo ayudarte a generar piezas de marketing para Hornero.")
        return {"pedido": pedido, "respuesta": mensaje}
    brief = _llamar_con_etapa(
        "Estratega",
        lambda: preparar_brief(pregunta, canal=pedido.canal, segmento=pedido.segmento,
                               promocion=pedido.promocion, vigencia=pedido.vigencia),
    )
    contexto = _crear_contexto(brief, pedido)
    return {"pedido": pedido, "brief": brief, "correcciones": 0,
            "contexto": contexto,
            "detalle": _detalle(estado, "Estratega · guía e historial",
                                json.dumps(brief["estrategia"], ensure_ascii=False, indent=2))}


def _redactor(estado):
    brief = estado["brief"]
    contexto = estado.get("contexto") or _crear_contexto(brief, estado["pedido"])
    entrada = _proyeccion(contexto, "redactor")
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
    pieza = _llamar_con_etapa("Redactor", lambda: _consultar(
        MensajeWhatsApp if estado["pedido"].canal == "WhatsApp" else Pieza,
        POLITICA_FUENTES +
        "ROL: REDACTOR\n"
        "Escribí título y texto completos, útiles y con personalidad, en voseo. "
        "La guía y el pedido mandan; el brief orienta.\n"
        "REDACCIÓN\n"
        "HECHOS EXPLÍCITOS y datos_del_pedido provienen literalmente del pedido. "
        "Usalos como autoridad para los beneficios que solicita el usuario; no los conviertas en pendientes. "
        "Usá decision.beneficio_elegido como beneficio adicional/elegido por el estratega. "
        "Si ese beneficio contradice un hecho explícito, conservá el hecho solicitado y señalá la contradicción. "
        "Sus datos_pendientes se omiten si son opcionales o se representan con marcadores si hacen falta. "
        "Para la vigencia usá vigencia_actual del pedido; si es null, usá marcadores en las fechas "
        "requeridas por la plantilla aunque el estratega haya omitido anotarlas como pendientes. "
        "Si requiere_contacto_directo es true, cerrá con una vía de contacto; en email alcanza "
        "invitar a responder este correo. Ese cierre acompaña al botón sin agregar otra promoción. "
        "La decisión no autoriza datos ausentes de sus fuentes originales. "
        "promocion_solicitada refleja solo el pedido inicial. Las plantillas recibidas ya corresponden "
        "a las promociones elegidas; conservá sus cláusulas y ubicación según el canal. "
        "Redactá con los hechos respaldados "
        "y usá marcadores para los datos necesarios ausentes. Cumplí controles_formato; "
        "los emojis son opcionales y el largo ideal es una recomendación. "
        "En email titulo es el asunto; representá el botón como [Botón: texto].\n"
        "CORRECCIÓN\n"
        "Resolvé todos los ajustes juntos usando las fuentes originales. "
        "La comprobacion_datos del revisor señala datos a contrastar, no autoriza valores nuevos. "
        "Si una cita falló, contrastá el dato con el catálogo fuentes; no inventes una cita para sostenerlo. "
        "Quitá invenciones o reemplazalas por marcadores. Conservá lo que ya cumple. "
        "Entregá siempre la pieza completa, también cuando tenga datos pendientes." + instrucciones_canal,
        entrada,
    ))
    if estado["pedido"].canal == "WhatsApp":
        pieza = Pieza(titulo="", texto=pieza.cuerpo)
        fuentes = brief["pedido"] + " " + json.dumps(brief["reglas_aplicables"], ensure_ascii=False)
        conocidos = [m.group().rstrip(".,;!?\"'") for m in PATRON_ENLACE.finditer(fuentes)]
        beneficio = brief.get("beneficio_elegido")
        es_promocion = (bool(beneficio["promociones"]) or beneficio["origen"] == "pendiente") if beneficio else estado["pedido"].promocion != "ninguna"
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
    contexto = estado.get("contexto") or _crear_contexto(brief, pedido)
    fuentes = contexto.fuentes
    formato = validar_formato(pedido.canal, pieza.titulo, pieza.texto)
    editorial = _llamar_con_etapa("Revisor", lambda: _consultar(
        Revision,
        POLITICA_FUENTES +
        "ROL: REVISOR\n"
        "Evaluá la pieza mediante estos dos pasos, en orden.\n"
        "1. COMPROBACIÓN DE DATOS\n"
        "Contrastá la pieza con beneficio_elegido y sus fuentes originales. No elijas otro beneficio "
        "en cada revisión. El historial no es fuente para autorizar beneficios ni promociones actuales. "
        "Si la decisión contradice sus fuentes, señalá esa "
        "contradicción concreta; no la trates como una fuente nueva. "
        "Completá comprobacion_datos con cada beneficio, porcentaje, importe, código, fecha, enlace, "
        "contacto y condición concreta presente en la pieza. Indicá su aspecto; "
        "no agrupes un beneficio con su código, vigencia o condiciones: se comprueban por separado. "
        "Para cada dato copiá en fuente_id el identificador exacto del catálogo fuentes y en evidencia "
        "una cita breve literal del texto de esa fuente. Se permiten comillas externas que solo "
        "delimitan la cita; no paráfrasis ni explicaciones dentro de la cita. "
        "Python verifica que el identificador exista y la cita esté en esa fuente. "
        "Ni la pieza ni el brief ni las observaciones son fuentes citables. "
        "Marcá respaldado si el pedido o la guía lo autoriza. El historial no respalda beneficios ni "
        "promociones actuales; solo sirve para evitar repeticiones. Marcá sin_respaldo si no encontrás "
        "evidencia; no inventes citas. Para un beneficio_explicito, usá la cita y el fuente_id de "
        "hechos_explicitos, que registran literalmente el pedido. "
        "Una fecha histórica no se vuelve actual por aparecer literalmente en un antecedente. "
        "Con vigencia_actual null, las fechas "
        "de la promoción deben quedar como marcadores. "
        "Para marcador o sin_respaldo usá fuente_id y evidencia vacíos; "
        "un marcador no es un dato inventado. Si un dato de la pieza está escrito literalmente "
        "como [PENDIENTE: ...] o [beneficio a definir], clasificá ese dato como marcador, nunca "
        "como sin_respaldo. "
        "Si no hay datos de estas clases, la lista queda vacía. "
        "Si hay datos sin respaldo, usá corregir e indicá quitarlos o reemplazarlos por marcadores. "
        "Revisá también datos introducidos en la segunda redacción.\n"
        "2. REVISIÓN EDITORIAL\n"
        "Comprobá requisitos aplicables de guía y pedido. Si la guía exige un beneficio que el "
        "pedido no define y la pieza lo representa con [PENDIENTE: beneficio a definir] y deja "
        "pendientes sus legales, no pidas ni elijas un beneficio: ese marcador es la respuesta "
        "acordada para no inventar. Si el resto cumple, aprobá la pieza; no la desapruebes solo "
        "porque el beneficio y sus legales están marcados como pendientes. "
        "Python proporciona errores_formato: no recalcules largos, hashtags ni emojis. "
        "No bloquees por recomendaciones, expresiones publicitarias generales ni voseo correcto. "
        "No afirmes que falta algo presente: titulo es el asunto y [Botón: texto] representa un botón. "
        "En contacto_directo copiá una frase literal de la pieza que ofrezca contacto (o null si falta). "
        "Si requiere_contacto_directo es true, esa frase es necesaria: invitar a responder al email "
        "cumple, mientras que un botón de compra o cupón por sí solo no es contacto. "
        "El historial permite variar enfoques sin prohibir fórmulas de empatía recomendadas.\n"
        "VEREDICTO\n"
        "Consolidá ajustes reales en observacion, breve y con la regla aplicable. "
        "Usá corregir solo para un defecto concreto que el redactor pueda reparar con las fuentes "
        "disponibles. Aprobá si cumple, incluso si conserva marcadores de datos obligatorios que el "
        "pedido no proporcionó. No agregues una pregunta al usuario por esos marcadores. "
        "No uses pedir_datos para que el redactor o el usuario inventen una oferta.",
        {**_proyeccion(contexto, "revisor"),
         "pieza": pieza.model_dump(),
         "errores_formato": formato},
    ))
    comprobaciones = [dato.model_dump() for dato in editorial.comprobacion_datos]
    texto_pieza = f"{pieza.titulo}\n{pieza.texto}"
    for dato in comprobaciones:
        literal = dato["dato"].strip()
        if (literal in texto_pieza and
                (literal.lower().startswith("[pendiente:") or literal.lower() == "[beneficio a definir]")):
            dato.update(resultado="marcador", fuente_id="", evidencia="")
    errores_evidencia = comprobar_citas(comprobaciones, fuentes)
    errores_evidencia.extend(comprobar_contacto(
        contexto.decision["requiere_contacto_directo"], editorial.contacto_directo, pieza.texto))
    observaciones = [f"- Formato: {error}" for error in formato]
    observaciones.extend(f"- Evidencia: {error}" for error in errores_evidencia)
    if editorial.veredicto != "aprobar" and editorial.observacion.strip():
        observaciones.append(editorial.observacion)
    veredicto = editorial.veredicto
    if errores_evidencia or (formato and veredicto == "aprobar"):
        veredicto = "corregir"
    revision = Revision(veredicto=veredicto,
                        contacto_directo=editorial.contacto_directo,
                        comprobacion_datos=[ComprobacionDato(**dato) for dato in comprobaciones],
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
    except ErrorProveedorPorEtapa as error:
        diagnostico = _diagnostico_proveedor(error.etapa, error.error)
        limitado = isinstance(error.error, RateLimitError)
        mensaje = ("Groq alcanzó su límite temporal. Probá de nuevo más tarde." if limitado
                   else "Groq no pudo completar el pedido. Probá de nuevo.")
        return {"respuesta": mensaje, "detalle": [{
            "titulo": "Diagnóstico técnico",
            "contenido": json.dumps(diagnostico, ensure_ascii=False, indent=2),
        }]}
    except RateLimitError:
        return {"respuesta": "Groq alcanzó su límite temporal. Probá de nuevo más tarde.", "detalle": []}
    except APIError:
        return {"respuesta": "Groq no pudo completar el pedido. Probá de nuevo.", "detalle": []}
    return {"respuesta": estado["respuesta"], "detalle": estado.get("detalle", [])}
