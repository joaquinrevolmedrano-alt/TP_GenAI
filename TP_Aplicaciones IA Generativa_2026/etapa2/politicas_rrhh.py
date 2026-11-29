"""Agente de políticas de RRHH: responde solo con el manual de Hornero (E2-02)."""

from functools import lru_cache

from langchain.agents import create_agent
from langchain_core.tools import tool
from sentence_transformers import SentenceTransformer

from comun import crear_llm, llamadas_a_tools
from rag_politicas import MODELO, abrir_indice

FRAGMENTOS = 4

PROMPT = """Sos el asistente de políticas de Recursos Humanos de Hornero. Respondés en \
español rioplatense, con trato de vos, preguntas de colaboradores sobre trabajo híbrido, \
reintegro de gastos, capacitación, licencias, beneficios y código de conducta.

Reglas:
- El código te entrega, junto con la pregunta, los fragmentos del manual más cercanos a ella. \
Si falta información para algún tema de la pregunta, buscalo con la tool consultar_manual_rrhh \
(una consulta por tema) antes de decir que el manual no lo cubre. Nunca afirmes que el manual \
"no menciona" algo sin haberlo buscado.
- Respondé solo con lo que dicen los fragmentos recuperados. Nunca inventes políticas, \
montos, plazos ni requisitos.
- Si el manual no cubre la pregunta, decilo claramente y derivá a RRHH: portal \
"Mi Hornero" → Consultas o personas@hornero.com.ar. Que un fragmento se parezca al tema \
no alcanza: tiene que responder la pregunta.
- Citá la sección del manual entre paréntesis, por ejemplo (sección 2.1).
- Respondé breve y concreto. Incluí los pasos y plazos que el manual indica."""


@lru_cache(maxsize=1)
def _cargar():
    modelo = SentenceTransformer(MODELO, device="cpu")
    indice, chunks = abrir_indice(modelo)
    return modelo, indice, chunks


@tool
def consultar_manual_rrhh(consulta: str) -> list[str]:
    """Busca en el manual de políticas de RRHH de Hornero los fragmentos más relevantes
    para una consulta. Usá una consulta por tema. Devuelve fragmentos con su sección."""
    modelo, indice, chunks = _cargar()
    _, ids = indice.search(modelo.encode([consulta], normalize_embeddings=True), FRAGMENTOS)
    return [chunks[i] for i in ids[0]]


@lru_cache(maxsize=1)
def crear_agente_politicas():
    return create_agent(model=crear_llm(), tools=[consultar_manual_rrhh], system_prompt=PROMPT)


def consultar_politicas(pregunta: str) -> dict:
    """Responde con el manual. Devuelve {"respuesta", "detalle"} con un paso por consulta."""
    # Evidencia obligatoria: el código busca con la pregunta completa antes del agente.
    evidencia = consultar_manual_rrhh.invoke({"consulta": pregunta})
    entrada = (f"Pregunta del colaborador: {pregunta}\n\n"
               "Fragmentos del manual recuperados con esa pregunta:\n- " + "\n- ".join(evidencia))
    resultado = crear_agente_politicas().invoke(
        {"messages": [{"role": "user", "content": entrada}]},
        {"recursion_limit": 12},
    )
    mensajes = resultado["messages"]
    detalle = [{"titulo": "Manual RRHH · búsqueda con la pregunta completa",
                "contenido": "\n".join(evidencia)}]
    detalle += [{"titulo": f"Manual RRHH · {llamada['args'].get('consulta', '')}", "contenido": resultado_tool}
                for llamada, resultado_tool in llamadas_a_tools(mensajes)]
    return {"respuesta": mensajes[-1].content, "detalle": detalle}
