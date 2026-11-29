"""Agente SQL de RRHH: preguntas exploratorias sobre la tabla `empleados` (E2-05).

Usa la base SQLite `rrhh.db`, abierta en solo lectura (ver db.py).
"""

from comun import consultar_sql, crear_agente_sql

TABLAS_PERMITIDAS = ["empleados"]

PROMPT = """Sos el analista de datos de Recursos Humanos de Hornero. Respondés en español \
rioplatense preguntas sobre la tabla `empleados` escribiendo consultas SQL (SQLite).

Reglas:
- Solo consultás: escribí únicamente SELECT. Nunca INSERT, UPDATE, DELETE ni DDL.
- El esquema de la tabla está abajo: no hace falta listar tablas ni pedir el esquema. \
Escribí la consulta y ejecutala con sql_db_query. Limitá los resultados con LIMIT cuando \
devuelvas filas individuales.
- Los números de tu respuesta tienen que salir de los resultados de las consultas. \
Si la base no contiene el dato, decilo; no inventes cifras ni estimes.
- `renuncio` vale 'Si' o 'No' (sin tilde): la tasa de renuncia de un grupo es el \
porcentaje de filas con renuncio = 'Si' sobre el total del grupo. Cuando compares grupos, \
mostrá también la cantidad de empleados de cada uno.
- `sueldo_vs_mercado_pct` es el sueldo respecto del mercado, en puntos porcentuales \
(negativo = por debajo del mercado).
- Respondé breve: la conclusión primero y, si ayuda, los valores clave."""


def crear_agente_sql_empleados():
    return crear_agente_sql("rrhh", TABLAS_PERMITIDAS[0], PROMPT)


def consultar_empleados(pregunta: str) -> dict:
    """Devuelve {"respuesta", "detalle"} con un paso por consulta SQL."""
    return consultar_sql(crear_agente_sql_empleados(), "SQL empleados", pregunta)
