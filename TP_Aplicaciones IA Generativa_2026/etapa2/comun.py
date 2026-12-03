"""Piezas compartidas por los agentes de la Etapa 2: el modelo de Groq, los pasos del detalle,
el error del proveedor, el agente SQL y el supervisor de un área."""

import os
from functools import lru_cache
from pathlib import Path

from dotenv import load_dotenv
from groq import APIError, RateLimitError
from langchain.agents import create_agent
from langchain_community.agent_toolkits import SQLDatabaseToolkit
from langchain_community.utilities import SQLDatabase
from langchain_groq import ChatGroq

from db import crear_engine

ENV = Path(__file__).resolve().parents[1] / ".env"  # el mismo .env de la raíz del TP que usa Etapa 1
MODELO_LLM = "openai/gpt-oss-20b"
ERRORES_DEL_PROVEEDOR = (RateLimitError, APIError)


def crear_llm(timeout: int = 30) -> ChatGroq:
    """Modelo de todos los agentes. Con reasoning_effort="low": con el valor por defecto,
    gpt-oss-20b a veces razona hasta agotar los tokens de salida y devuelve una respuesta vacía."""
    load_dotenv(ENV)
    return ChatGroq(api_key=os.getenv("GROQ_API_KEY"), model=MODELO_LLM, temperature=0,
                    reasoning_effort="low", timeout=timeout, max_retries=2)


def llamadas_a_tools(mensajes) -> list[tuple[dict, str]]:
    """(llamada, resultado) por cada llamada a una tool de un agente, en orden."""
    salidas = {m.tool_call_id: m.content for m in mensajes if m.type == "tool"}
    return [(llamada, str(salidas.get(llamada["id"], "")))
            for m in mensajes for llamada in (getattr(m, "tool_calls", None) or [])]


def error_del_proveedor(error: Exception, origen: str) -> dict:
    """Respuesta controlada ante un error de Groq: se informa sin inventar contenido."""
    motivo = "alcanzó su límite de uso" if isinstance(error, RateLimitError) else "devolvió un error"
    return {"respuesta": f"No pude responder: el proveedor del modelo (Groq) {motivo}. "
                         "Probá de nuevo en unos segundos.",
            "detalle": [{"titulo": f"{origen} › error del proveedor",
                         "contenido": f"{type(error).__name__}: {str(error)[:300]}"}]}


@lru_cache(maxsize=None)
def crear_agente_sql(area: str, tabla: str, prompt: str):
    """Agente con SQLDatabaseToolkit sobre la base SQLite del área, abierta en solo lectura.

    Solo recibe la tool que ejecuta SQL: el esquema ya va en el prompt (lo carga el código) y el
    revisor de consultas del toolkit (sql_db_query_checker) agrega una llamada al modelo por
    consulta. Si una consulta falla, SQLite devuelve el error y el agente la corrige.
    """
    llm = crear_llm()
    base = SQLDatabase(crear_engine(area), include_tables=[tabla], sample_rows_in_table_info=3)
    herramientas = [t for t in SQLDatabaseToolkit(db=base, llm=llm).get_tools() if t.name == "sql_db_query"]
    return create_agent(model=llm, tools=herramientas,
                        system_prompt=f"{prompt}\n\nEsquema de la base:\n{base.get_table_info()}")


def consultar_sql(agente, origen: str, pregunta: str) -> dict:
    """Ejecuta el agente SQL. Devuelve {"respuesta", "detalle"} con un paso por consulta."""
    resultado = agente.invoke({"messages": [{"role": "user", "content": pregunta}]},
                              {"recursion_limit": 25})
    mensajes = resultado["messages"]
    detalle = [{"titulo": f"{origen} · {llamada['name']}",
                "contenido": str(llamada["args"].get("query") or llamada["args"])}
               for llamada, _ in llamadas_a_tools(mensajes)]
    return {"respuesta": mensajes[-1].content, "detalle": detalle}


def registrar_pasos(detalle: list[dict], origen: str, resultado: dict) -> str:
    """Suma los pasos de un subagente al detalle del supervisor y devuelve su respuesta."""
    detalle.extend({"titulo": f"{origen} › {p['titulo']}", "contenido": p["contenido"]}
                   for p in resultado["detalle"])
    return resultado["respuesta"]


def consultar_con_supervisor(area: str, prompt: str, crear_tools, pregunta: str) -> dict:
    """Supervisor de un área: decide qué subagente-tool usar. `crear_tools(detalle)` arma las
    tools, que registran en `detalle` los pasos de cada subagente. Devuelve {"respuesta", "detalle"}."""
    detalle: list[dict] = []
    supervisor = create_agent(model=crear_llm(timeout=45), tools=crear_tools(detalle), system_prompt=prompt)
    try:
        resultado = supervisor.invoke({"messages": [{"role": "user", "content": pregunta}]},
                                      {"recursion_limit": 16})
    except ERRORES_DEL_PROVEEDOR as error:
        falla = error_del_proveedor(error, area)
        return {"respuesta": falla["respuesta"], "detalle": falla["detalle"] + detalle}
    mensajes = resultado["messages"]
    delegadas = [llamada["name"] for llamada, _ in llamadas_a_tools(mensajes)]
    detalle.insert(0, {"titulo": f"{area} › delegación",
                       "contenido": ", ".join(delegadas) or "Sin tools: fuera de alcance o respuesta directa."})
    return {"respuesta": mensajes[-1].content, "detalle": detalle}
