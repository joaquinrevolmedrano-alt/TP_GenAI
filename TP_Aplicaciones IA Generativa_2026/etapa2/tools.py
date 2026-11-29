"""Catálogo de las tools de la Etapa 2, por área.

Cada tool vive en el módulo de su responsabilidad; acá se reúnen para tener un solo lugar
donde ver qué puede hacer el sistema. Las tools de Marketing están en `etapa1/tools.py` y
se usan a través de `marketing.py`.
"""

from attrition import interpretar_modelo, predecir_renuncia, simular_escenario
from politicas_rrhh import consultar_manual_rrhh
from prediccion_ventas import (interpretar_modelo_ventas, predecir_ventas,
                               pronosticar_ventas_proxima_semana, simular_escenario_ventas)

TOOLS_RRHH = [consultar_manual_rrhh, predecir_renuncia, interpretar_modelo, simular_escenario]
TOOLS_SUPPLY = [predecir_ventas, interpretar_modelo_ventas, simular_escenario_ventas,
                pronosticar_ventas_proxima_semana]
# Las consultas SQL de empleados y ventas usan las tools de SQLDatabaseToolkit (ver
# sql_empleados.py y sql_ventas.py).
