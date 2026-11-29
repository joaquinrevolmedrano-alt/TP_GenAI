"""Especialista de RRHH: supervisa las tres fuentes del área y responde con ellas.

Patrón de la Clase 4 (orquestador con subagentes): cada pieza es un agente propio con sus
fuentes y se expone al supervisor como una tool. Mínimo privilegio: el supervisor no tiene
acceso directo a datos ni a documentos, solo a estas tres tools de RRHH.
"""

from langchain_core.tools import tool

from comun import consultar_con_supervisor, registrar_pasos
from analisis_attrition import consultar_attrition
from politicas_rrhh import consultar_politicas
from sql_empleados import consultar_empleados

PROMPT = """Sos el especialista de Recursos Humanos de Hornero. Respondés en español \
rioplatense coordinando tres fuentes, cada una disponible como tool:
- politicas_rrhh: manual de políticas (trabajo híbrido, reintegro de gastos, capacitación, \
licencias, beneficios, código de conducta). Para preguntas de colaboradores sobre normas.
- datos_empleados: consultas exploratorias sobre la nómina de empleados (conteos, promedios, \
tasas de renuncia por área, centro, nivel o modalidad).
- modelo_attrition: modelo de machine learning de renuncias. Qué factores las explican, \
probabilidad de un empleado y simulaciones de escenarios ("qué pasa si...").

Reglas:
- Elegí la tool según la fuente que responde la pregunta. Hacé UNA sola llamada por fuente: \
si varias partes de la pregunta son de la misma fuente, mandalas juntas en una única llamada \
(por ejemplo "¿qué área y qué centro tienen la mayor tasa de renuncia?"). Solo si hay partes \
de fuentes distintas llamás a más de una tool, y después combinás las respuestas.
- Pasale a cada tool la pregunta completa de su fuente, sin resumirla ni cambiar números.
- Las cifras y las políticas de tu respuesta salen de las tools. Nunca las inventes ni las \
completes de memoria.
- Si una tool informa que no tiene el dato, transmitilo tal cual.
- Solo respondés temas de Recursos Humanos de Hornero. Para cualquier otro tema, decí que \
está fuera de tu alcance y no llames a ninguna tool.
- Respondé breve: la conclusión primero y después los valores clave."""


def _crear_tools(detalle: list[dict]):
    """Tools del supervisor. Cada una registra en `detalle` los pasos de su subagente."""

    def _registrar(origen: str, resultado: dict) -> str:
        return registrar_pasos(detalle, origen, resultado)

    @tool
    def politicas_rrhh(pregunta: str) -> str:
        """Responde con el manual de políticas de RRHH: trabajo híbrido, reintegro de gastos,
        capacitación, licencias, beneficios y código de conducta. Pasá la pregunta completa."""
        return _registrar("Políticas", consultar_politicas(pregunta))

    @tool
    def datos_empleados(pregunta: str) -> str:
        """Responde preguntas exploratorias sobre la nómina de empleados consultando la base:
        conteos, promedios y tasas de renuncia por área, centro, nivel o modalidad.
        Pasá la pregunta completa."""
        return _registrar("Datos empleados", consultar_empleados(pregunta))

    @tool
    def modelo_attrition(pregunta: str) -> str:
        """Usa el modelo de renuncias: qué factores las explican, probabilidad de renuncia de
        un empleado y simulaciones de escenarios (sueldos, horas extra, capacitaciones...).
        Pasá la pregunta completa."""
        return _registrar("Attrition", consultar_attrition(pregunta))

    return [politicas_rrhh, datos_empleados, modelo_attrition]


def consultar_rrhh(pregunta: str) -> dict:
    """Punto de entrada del especialista. Devuelve {"respuesta", "detalle"}."""
    return consultar_con_supervisor("RRHH", PROMPT, _crear_tools, pregunta)
