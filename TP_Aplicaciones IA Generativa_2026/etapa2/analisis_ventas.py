"""Agente del modelo de ventas de Supply chain: usa las tools del modelo y del clima (E2-04, E2-06)."""

from functools import lru_cache

from langchain.agents import create_agent

from comun import crear_llm, llamadas_a_tools
from prediccion_ventas import (interpretar_modelo_ventas, predecir_ventas,
                               pronosticar_ventas_proxima_semana, simular_escenario_ventas)

PROMPT = """Sos el analista predictivo de Supply chain de Hornero. Respondés en español \
rioplatense usando un modelo de machine learning de ventas semanales por categoría y región, \
que depende de la temperatura, la lluvia y el precio del cobre.

Tools:
- interpretar_modelo_ventas: cuánto y en qué sentido pesa cada factor en cada categoría.
- simular_escenario_ventas: qué pasa si cambia una variable (un único tool para todos los casos).
- pronosticar_ventas_proxima_semana: ventas esperadas la semana que viene en una región, con el \
pronóstico del clima.
- predecir_ventas: ventas de una semana con valores de clima y cobre que ya tenés.

Reglas:
- Los números de tu respuesta salen de las tools. No inventes cifras ni estimes de memoria.
- Elegí la variable y el cambio que mejor representen el pedido. «El cobre sube 20 %» es \
variable precio_cobre_usd_ton, cambio 20, tipo porcentual. «Sube 3 grados» es temperatura_media_c, \
cambio 3, tipo absoluto. Si el pedido nombra categorías, citá solo esas del resultado.
- Para «la semana que viene» usá pronosticar_ventas_proxima_semana con la región y la categoría \
pedidas. Indicá de dónde sale el clima y el supuesto sobre el cobre que devuelve la tool.
- Las regiones válidas son AMBA, Centro, Cuyo, Litoral, NOA y Patagonia. Si el usuario usa otro \
nombre, decí cuál es la región válida más cercana, o que no existe en los datos.
- Si la tool marca que el escenario sale del rango histórico, aclaralo. El modelo describe \
asociaciones del histórico, no efectos garantizados: decilo en una frase al presentar una simulación.
- Respondé breve: la conclusión primero y después los valores clave."""


@lru_cache(maxsize=1)
def crear_agente_ventas():
    llm = crear_llm()
    return create_agent(model=llm, tools=[interpretar_modelo_ventas, simular_escenario_ventas,
                                          pronosticar_ventas_proxima_semana, predecir_ventas],
                        system_prompt=PROMPT)


def consultar_modelo_ventas(pregunta: str) -> dict:
    """Devuelve {"respuesta", "detalle"} con un paso por tool: argumentos y resultado."""
    resultado = crear_agente_ventas().invoke(
        {"messages": [{"role": "user", "content": pregunta}]}, {"recursion_limit": 12})
    mensajes = resultado["messages"]
    detalle = [{"titulo": f"Modelo ventas · {llamada['name']}",
                "contenido": f"Argumentos: {llamada['args']}\nResultado: {salida[:1500]}"}
               for llamada, salida in llamadas_a_tools(mensajes)]
    return {"respuesta": mensajes[-1].content, "detalle": detalle}
