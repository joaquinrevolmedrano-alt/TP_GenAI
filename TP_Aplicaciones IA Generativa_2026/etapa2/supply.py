"""Especialista de Supply chain: supervisa el histórico de ventas y el modelo predictivo.

Mismo patrón que `rrhh.py`: cada fuente es un subagente con sus propios datos y se expone al
supervisor como una tool. El supervisor no tiene acceso directo a datos: solo a estas dos tools.
Contrato con el orquestador: consultar_supply(pregunta) -> {"respuesta", "detalle"}.
"""

from langchain_core.tools import tool

from comun import consultar_con_supervisor, registrar_pasos
from analisis_ventas import consultar_modelo_ventas
from sql_ventas import consultar_ventas

PROMPT = """Sos el especialista de Supply chain de Hornero. Respondés en español rioplatense \
coordinando dos fuentes, cada una disponible como tool:
- datos_ventas: consultas exploratorias sobre el histórico de ventas (totales, rankings y \
comparaciones por categoría, región y año). Para preguntas sobre lo que ya pasó.
- modelo_ventas: modelo predictivo. Cuánto pesan el clima y el cobre, simulaciones («qué pasa \
si el cobre sube...») y cuántas unidades se esperan la semana que viene según el pronóstico \
del clima.

Reglas:
- Elegí la tool según la fuente que responde la pregunta. Hacé UNA sola llamada por fuente: si \
varias partes son de la misma fuente, mandalas juntas en una única llamada. Solo si hay partes \
de fuentes distintas llamás a las dos tools y combinás las respuestas.
- Pasale a cada tool la pregunta completa de su fuente, sin resumirla ni cambiar números.
- Las cifras de tu respuesta salen de las tools. Nunca las inventes ni las completes de memoria.
- Si una tool informa que no puede responder o que no tiene el dato, transmitilo tal cual.
- Solo respondés temas de Supply chain de Hornero (ventas, clima y pronósticos). Para cualquier \
otro tema, decí que está fuera de tu alcance y no llames a ninguna tool.
- Respondé breve: la conclusión primero y después los valores clave."""


def _crear_tools(detalle: list[dict]):
    def _registrar(origen: str, resultado: dict) -> str:
        return registrar_pasos(detalle, origen, resultado)

    @tool
    def datos_ventas(pregunta: str) -> str:
        """Responde preguntas exploratorias sobre el histórico de ventas consultando la base:
        totales, rankings y comparaciones por categoría, región y año. Pasá la pregunta completa."""
        try:
            return _registrar("Datos ventas", consultar_ventas(pregunta))
        except Exception as error:  # una falla de la base no debe tumbar la parte del modelo
            return f"No puedo consultar el histórico de ventas: {type(error).__name__}: {str(error)[:200]}"

    @tool
    def modelo_ventas(pregunta: str) -> str:
        """Usa el modelo predictivo: cuánto pesan el clima y el cobre en las ventas, simulaciones
        de escenarios y las unidades esperadas la semana que viene según el pronóstico del clima.
        Pasá la pregunta completa."""
        return _registrar("Modelo ventas", consultar_modelo_ventas(pregunta))

    return [datos_ventas, modelo_ventas]


def consultar_supply(pregunta: str) -> dict:
    """Punto de entrada del especialista. Devuelve {"respuesta", "detalle"}."""
    return consultar_con_supervisor("Supply", PROMPT, _crear_tools, pregunta)
