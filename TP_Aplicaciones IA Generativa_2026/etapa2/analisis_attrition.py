"""Agente de attrition de RRHH: usa el modelo de renuncias a través de tools (E2-03)."""

from functools import lru_cache

from langchain.agents import create_agent

from comun import crear_llm, llamadas_a_tools
from attrition import interpretar_modelo, predecir_renuncia, simular_escenario

PROMPT = """Sos el analista de rotación de personal de Recursos Humanos de Hornero. Respondés \
en español rioplatense usando un modelo de machine learning que estima la probabilidad de \
renuncia de cada empleado.

Tools:
- interpretar_modelo: qué variables explican las renuncias y en qué sentido.
- predecir_renuncia: probabilidad de un empleado concreto (por id).
- simular_escenario: qué pasa si cambia una variable (un único tool para todos los casos).

Reglas:
- Los números de tu respuesta salen de las tools. No inventes cifras ni estimes de memoria.
- "En riesgo" significa probabilidad de renuncia >= 0,5 (el umbral que devuelven las tools).
- Para simular elegí la variable y el cambio que mejor representen el pedido. "Acercar el sueldo \
N puntos al mercado" es variable sueldo_vs_mercado_pct, cambio N, tipo "absoluto", tope 0: \
quien ya está en o sobre el mercado no cambia. "Puntos" es siempre tipo "absoluto"; "tipo \
porcentual" es solo para cambios relativos como "bajar 20 % las horas extra".
- Las renuncias esperadas y los empleados en riesgo son cantidades de empleados, no puntos.
- Si piden una variable que el modelo no usa (por ejemplo el monto exacto del sueldo bruto), \
decilo y proponé la variable equivalente.
- El modelo describe asociaciones de los datos, no efectos garantizados: aclaralo en una \
frase cuando presentes una simulación.
- Respondé breve: la conclusión primero y después los valores clave."""


@lru_cache(maxsize=1)
def crear_agente_attrition():
    llm = crear_llm()
    return create_agent(model=llm, tools=[interpretar_modelo, predecir_renuncia, simular_escenario],
                        system_prompt=PROMPT)


def consultar_attrition(pregunta: str) -> dict:
    """Devuelve {"respuesta", "detalle"} con un paso por tool: argumentos y resultado."""
    resultado = crear_agente_attrition().invoke(
        {"messages": [{"role": "user", "content": pregunta}]}, {"recursion_limit": 12})
    mensajes = resultado["messages"]
    detalle = [{"titulo": f"Attrition · {llamada['name']}",
                "contenido": f"Argumentos: {llamada['args']}\nResultado: {salida[:1500]}"}
               for llamada, salida in llamadas_a_tools(mensajes)]
    return {"respuesta": mensajes[-1].content, "detalle": detalle}
