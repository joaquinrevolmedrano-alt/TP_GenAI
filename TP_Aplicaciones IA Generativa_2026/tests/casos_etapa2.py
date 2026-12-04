"""Casos de la Etapa 2 con modelo y especialistas simulados (sin Groq ni base de datos).

Se ejecuta en su propio proceso desde test_etapa2.py porque Etapa 1 y Etapa 2 tienen
módulos con los mismos nombres (agentes, tools).
"""
import json
import sys
import unittest
from datetime import date
from pathlib import Path
from unittest.mock import patch

import httpx
from groq import BadRequestError, RateLimitError

BASE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(BASE / "etapa2"))

import agentes  # noqa: E402  (orquestador de Etapa 2)
import comun  # noqa: E402
import clima  # noqa: E402
import db  # noqa: E402
import marketing  # noqa: E402
import attrition  # noqa: E402
import prediccion_ventas as pv  # noqa: E402
import rag_politicas  # noqa: E402


def especialista(texto):
    llamadas = []

    def consultar(pregunta):
        llamadas.append(pregunta)
        return {"respuesta": texto, "detalle": [{"titulo": "paso", "contenido": "c"}]}

    consultar.llamadas = llamadas
    return consultar


class OrquestadorTest(unittest.TestCase):
    def ejecutar(self, ruta, **fakes):
        especialistas = {a: fakes.get(a, especialista(f"respuesta de {a}")) for a in agentes.AREAS}
        with patch.object(agentes, "_decidir_ruta", return_value=ruta), \
                patch.dict(agentes.ESPECIALISTAS, especialistas):
            return agentes.responder("pregunta"), especialistas

    def test_una_area_devuelve_su_respuesta_sin_reescribirla(self):
        resultado, esp = self.ejecutar(agentes.Ruta(rrhh="parte de rrhh"), rrhh=especialista("Son 3 días."))
        self.assertEqual(resultado["respuesta"], "Son 3 días.")
        self.assertEqual(esp["rrhh"].llamadas, ["parte de rrhh"])
        self.assertEqual(esp["marketing"].llamadas, [])
        self.assertEqual(esp["supply"].llamadas, [])

    def test_dos_areas_reciben_cada_una_su_parte(self):
        resultado, esp = self.ejecutar(agentes.Ruta(rrhh="parte rrhh", supply="parte supply"))
        self.assertEqual(esp["rrhh"].llamadas, ["parte rrhh"])
        self.assertEqual(esp["supply"].llamadas, ["parte supply"])
        self.assertIn("**Recursos Humanos**\nrespuesta de rrhh", resultado["respuesta"])
        self.assertIn("**Supply chain**\nrespuesta de supply", resultado["respuesta"])

    def test_fuera_de_alcance_se_rechaza_sin_llamar_especialistas(self):
        resultado, esp = self.ejecutar(agentes.Ruta())
        self.assertEqual(resultado["respuesta"], agentes.RECHAZO)
        self.assertTrue(all(not e.llamadas for e in esp.values()))

    def test_detalle_incluye_ruta_pasos_prefijados_y_tiempos(self):
        resultado, _ = self.ejecutar(agentes.Ruta(rrhh="parte"))
        titulos = [p["titulo"] for p in resultado["detalle"]]
        self.assertEqual(titulos[0], "Orquestador › ruta")
        self.assertIn("Recursos Humanos › paso", titulos)
        self.assertEqual(titulos[-1], "Tiempo de respuesta")
        self.assertIn("Total:", resultado["detalle"][-1]["contenido"])
        for paso in resultado["detalle"]:
            self.assertEqual(set(paso), {"titulo", "contenido"})

    def test_supply_ausente_informa_que_no_esta_disponible(self):
        with patch.dict(sys.modules, {"supply": None}):  # fuerza ImportError aunque exista el módulo
            resultado = agentes.consultar_supply("¿ventas?")
        self.assertIn("todavía no está disponible", resultado["respuesta"])
        self.assertEqual(resultado["detalle"], [])

    def test_error_del_proveedor_no_rompe_ni_inventa(self):
        error = RateLimitError("límite", response=httpx.Response(
            429, request=httpx.Request("POST", "https://api.groq.com")), body=None)
        with patch.object(agentes, "_decidir_ruta", side_effect=error):
            resultado = agentes.responder("pregunta")
        self.assertIn("alcanzó su límite", resultado["respuesta"])
        self.assertEqual(resultado["detalle"][0]["titulo"], "Orquestador › error del proveedor")

    def test_router_usa_el_segundo_formato_si_groq_rechaza_el_primero(self):
        class Fake:
            def __init__(self, resultado):
                self.resultado, self.llamadas = resultado, 0

            def invoke(self, mensajes):
                self.llamadas += 1
                if isinstance(self.resultado, Exception):
                    raise self.resultado
                return self.resultado

        rechazo = BadRequestError("tool_use_failed", response=httpx.Response(
            400, request=httpx.Request("POST", "https://api.groq.com")), body=None)
        ruta = agentes.Ruta(rrhh="tema de RRHH")
        principal, respaldo = Fake(rechazo), Fake(ruta)
        with patch.object(agentes, "_routers", return_value=(principal, respaldo)):
            self.assertEqual(agentes._decidir_ruta("pregunta"), ruta)
        self.assertEqual((principal.llamadas, respaldo.llamadas), (1, 1))
        # un límite de uso (429) no se reintenta por otro camino: se informa
        limite = RateLimitError("límite", response=httpx.Response(
            429, request=httpx.Request("POST", "https://api.groq.com")), body=None)
        principal, respaldo = Fake(limite), Fake(ruta)
        with patch.object(agentes, "_routers", return_value=(principal, respaldo)), \
                self.assertRaises(RateLimitError):
            agentes._decidir_ruta("pregunta")
        self.assertEqual(respaldo.llamadas, 0)


class AdaptadorMarketingTest(unittest.TestCase):
    def test_cargar_marketing_no_pisa_los_modulos_de_etapa2(self):
        import tools  # tools.py de Etapa 2

        modulo = marketing._cargar_etapa1()
        self.assertTrue(callable(modulo.responder))
        self.assertIs(sys.modules["tools"], tools)
        self.assertTrue(hasattr(sys.modules["tools"], "TOOLS_RRHH"))
        self.assertTrue(hasattr(sys.modules["agentes"], "ESPECIALISTAS"))
        self.assertNotIn(str(marketing.ETAPA1), sys.path)


class AttritionTest(unittest.TestCase):
    """Valores fijos de referencia (golden): verificados con un cálculo independiente en pandas."""

    def simular(self, **argumentos):
        return attrition.simular_escenario.invoke(argumentos)

    def test_acercar_el_sueldo_10_puntos_al_mercado_consulta_oficial_4(self):
        r = self.simular(variable="sueldo_vs_mercado_pct", cambio=10, tope=0)
        self.assertEqual((r["en_riesgo_antes"], r["en_riesgo_despues"]), (374, 256))
        self.assertEqual((r["dejan_de_estar_en_riesgo"], r["pasan_a_estar_en_riesgo"]), (118, 0))
        self.assertEqual(r["empleados_con_la_variable_modificada"], 1209)
        self.assertAlmostEqual(r["renuncias_esperadas_antes"], 565.8, places=1)

    def test_el_tope_no_mueve_a_quien_ya_esta_sobre_el_mercado(self):
        _, df, _ = attrition._estado()
        r = self.simular(variable="sueldo_vs_mercado_pct", cambio=10, tope=0)
        self.assertEqual(r["empleados_con_la_variable_modificada"], int((df["sueldo_vs_mercado_pct"] < 0).sum()))

    def test_un_cambio_porcentual_sobre_puntos_porcentuales_se_rechaza(self):
        r = self.simular(variable="sueldo_vs_mercado_pct", cambio=10, tipo="porcentual")
        self.assertIn("absoluto", r["error"])

    def test_el_resultado_se_recorta_al_rango_observado(self):
        r = self.simular(variable="satisfaccion_clima", cambio=5)
        self.assertLess(r["empleados_con_la_variable_modificada"], r["empleados_en_el_grupo"])  # los que ya están en 5

    def test_filtro_de_grupo_inexistente_informa_los_valores_posibles(self):
        r = self.simular(variable="horas_extra_mes", cambio=-5, filtro_columna="area", filtro_valor="Inexistente")
        self.assertIn("Operaciones", r["valores_posibles"])

    def test_menos_horas_extra_bajan_las_renuncias_esperadas(self):
        r = self.simular(variable="horas_extra_mes", cambio=-20, tipo="porcentual")
        self.assertLess(r["renuncias_esperadas_despues"], r["renuncias_esperadas_antes"])

    def test_prediccion_de_un_empleado_y_empleado_inexistente(self):
        r = attrition.predecir_renuncia.invoke({"id_empleado": 1001})
        self.assertTrue(0 < r["probabilidad_renuncia"] < 1)
        self.assertEqual(r["en_riesgo"], r["probabilidad_renuncia"] >= r["umbral_riesgo"])
        self.assertIn("error", attrition.predecir_renuncia.invoke({"id_empleado": 999999}))

    def test_interpretacion_factores_principales_y_sentido(self):
        r = attrition.interpretar_modelo.invoke({})
        filas = {f["variable"]: f for f in r["variables_ordenadas_por_importancia"]}
        principales = [f["variable"] for f in r["variables_ordenadas_por_importancia"][:2]]
        self.assertEqual(set(principales), {"satisfaccion_clima", "sueldo_vs_mercado_pct"})
        self.assertEqual(filas["satisfaccion_clima"]["sentido"], "reduce la renuncia")
        self.assertEqual(filas["horas_extra_mes"]["sentido"], "aumenta la renuncia")
        self.assertEqual(r["modelo"], "logistica")

    def test_los_dos_modelos_guardados_son_los_elegidos_por_la_regla(self):
        informe = json.loads((attrition.CARPETA_MODELOS / "attrition_metricas.json").read_text(encoding="utf-8"))
        self.assertEqual(informe["elegido"], "logistica")
        self.assertGreater(informe["sin_sueldo_bruto"]["logistica"]["cv"]["roc_auc"],
                           informe["sin_sueldo_bruto"]["lightgbm"]["cv"]["roc_auc"])
        ventas = json.loads((pv.CARPETA_MODELOS / "ventas_metricas.json").read_text(encoding="utf-8"))
        self.assertEqual(ventas["elegido"], "glm_poisson")
        self.assertLess(ventas["candidatos"]["glm_poisson"]["wape_cv"], ventas["candidatos"]["lightgbm"]["wape_cv"])


class ManualRrhhTest(unittest.TestCase):
    def test_el_manual_se_divide_en_33_fragmentos_por_estructura(self):
        fragmentos = rag_politicas.extraer_chunks()
        self.assertEqual(len(fragmentos), 33)
        self.assertEqual(sum(f.startswith("Licencias especiales — Licencia:") for f in fragmentos), 8)
        self.assertEqual(sum(f.startswith("Beneficios — ") for f in fragmentos), 6)
        self.assertEqual(sum(f.startswith("Código de conducta — 6.") for f in fragmentos), 4)

    def test_ningun_fragmento_arrastra_el_pie_de_pagina_ni_queda_vacio(self):
        for f in rag_politicas.extraer_chunks():
            self.assertNotIn("Uso interno", f)
            self.assertNotIn("Página", f)
            self.assertGreater(len(f.split(" — ", 1)[1].strip()), 10, f)

    def test_los_montos_y_plazos_viajan_con_su_concepto(self):
        internet = next(f for f in rag_politicas.extraer_chunks() if "2.1 Gastos de conectividad" in f)
        self.assertIn("$25.000", internet)
        self.assertIn("antes del día 5", internet)
        mudanza = next(f for f in rag_politicas.extraer_chunks() if "Mudanza" in f)
        self.assertIn("2 días hábiles", mudanza)


class ComunTest(unittest.TestCase):
    def mensajes(self):
        from types import SimpleNamespace
        ia = SimpleNamespace(type="ai", content="", tool_calls=[
            {"id": "1", "name": "sql_db_query", "args": {"query": "select 1"}},
            {"id": "2", "name": "otra", "args": {"x": 5}}])
        resultado = SimpleNamespace(type="tool", tool_call_id="1", content="[(1,)]")
        final = SimpleNamespace(type="ai", content="listo", tool_calls=[])
        return [ia, resultado, final]

    def test_llamadas_a_tools_une_cada_llamada_con_su_resultado(self):
        pares = comun.llamadas_a_tools(self.mensajes())
        self.assertEqual([(l["name"], r) for l, r in pares], [("sql_db_query", "[(1,)]"), ("otra", "")])

    def test_el_agente_sql_deja_un_paso_por_consulta_con_el_sql_en_el_contenido(self):
        from types import SimpleNamespace
        agente = SimpleNamespace(invoke=lambda *a, **k: {"messages": self.mensajes()})
        r = comun.consultar_sql(agente, "SQL prueba", "p")
        self.assertEqual(r["respuesta"], "listo")
        self.assertEqual(r["detalle"][0], {"titulo": "SQL prueba · sql_db_query", "contenido": "select 1"})
        self.assertEqual(r["detalle"][1]["contenido"], "{'x': 5}")

    def test_error_del_proveedor_distingue_limite_de_otro_error(self):
        from groq import APIError
        limite = RateLimitError("l", response=httpx.Response(429, request=httpx.Request("POST", "https://x")), body=None)
        otro = APIError("fallo", request=httpx.Request("POST", "https://x"), body=None)
        self.assertIn("alcanzó su límite", comun.error_del_proveedor(limite, "RRHH")["respuesta"])
        r = comun.error_del_proveedor(otro, "RRHH")
        self.assertIn("devolvió un error", r["respuesta"])
        self.assertEqual(r["detalle"][0]["titulo"], "RRHH › error del proveedor")

    def test_el_supervisor_informa_el_error_del_proveedor_y_conserva_los_pasos_ya_hechos(self):
        from types import SimpleNamespace
        error = RateLimitError("l", response=httpx.Response(429, request=httpx.Request("POST", "https://x")), body=None)

        def crear_tools(detalle):
            detalle.append({"titulo": "paso previo", "contenido": "c"})
            return []

        agente = SimpleNamespace(invoke=lambda *a, **k: (_ for _ in ()).throw(error))
        with patch.object(comun, "create_agent", return_value=agente), patch.object(comun, "crear_llm"):
            r = comun.consultar_con_supervisor("RRHH", "prompt", crear_tools, "p")
        self.assertIn("alcanzó su límite", r["respuesta"])
        self.assertEqual([p["titulo"] for p in r["detalle"]], ["RRHH › error del proveedor", "paso previo"])

    def test_el_supervisor_registra_la_delegacion_primero(self):
        from types import SimpleNamespace
        agente = SimpleNamespace(invoke=lambda *a, **k: {"messages": self.mensajes()})
        with patch.object(comun, "create_agent", return_value=agente), patch.object(comun, "crear_llm"):
            r = comun.consultar_con_supervisor("Supply", "prompt", lambda _detalle: [], "p")
        self.assertEqual(r["detalle"][0], {"titulo": "Supply › delegación", "contenido": "sql_db_query, otra"})
        self.assertEqual(r["respuesta"], "listo")

    def test_el_agente_sql_recibe_solo_la_tool_que_ejecuta_consultas(self):
        from langchain_core.language_models.fake_chat_models import FakeListChatModel
        captura = {}
        with patch.object(comun, "create_agent", side_effect=lambda **k: captura.update(k)), \
                patch.object(comun, "crear_llm", return_value=FakeListChatModel(responses=[""])):
            comun.crear_agente_sql.cache_clear()
            comun.crear_agente_sql("rrhh", "empleados", "PROMPT")
            comun.crear_agente_sql.cache_clear()
        self.assertEqual([t.name for t in captura["tools"]], ["sql_db_query"])
        self.assertIn("CREATE TABLE empleados", captura["system_prompt"])


class ImportsTardiosDeMarketingTest(unittest.TestCase):
    """Etapa 1 importa `rag_guia` dentro de una función, al usarla: con el adaptador anterior,
    que quitaba etapa1/ de sys.path al terminar de cargar, eso fallaba en plena consulta."""

    def test_los_modulos_sin_choque_quedan_cargados_y_los_que_chocan_se_intercambian(self):
        import tools as tools_etapa2

        marketing._cargar_etapa1()
        self.assertIn("rag_guia", sys.modules)  # nombre exclusivo de Etapa 1: sigue disponible
        with marketing._modulos_de_etapa1():
            from rag_guia import MODELO  # noqa: F401  (import tardío, como en etapa1/tools.py)
            import tools as tools_dentro
            self.assertTrue(hasattr(tools_dentro, "consultar_guia_marca"))
            self.assertFalse(hasattr(tools_dentro, "TOOLS_RRHH"))
            self.assertIn(str(marketing.ETAPA1), sys.path)
        self.assertIs(sys.modules["tools"], tools_etapa2)
        self.assertNotIn(str(marketing.ETAPA1), sys.path)

    def test_los_nombres_que_chocan_se_calculan_de_las_carpetas(self):
        self.assertTrue({"tools", "agentes"} <= marketing._chocan())
        self.assertNotIn("rag_guia", marketing._chocan())

    def test_la_llamada_a_marketing_corre_con_los_modulos_de_etapa1(self):
        visto = {}

        def falso_responder(pregunta):
            import tools
            visto["tools_de_etapa1"] = hasattr(tools, "consultar_guia_marca")
            return {"respuesta": "ok", "detalle": []}

        modulo = marketing._cargar_etapa1()
        with patch.object(modulo, "responder", side_effect=falso_responder):
            self.assertEqual(marketing.consultar_marketing("p")["respuesta"], "ok")
        self.assertTrue(visto["tools_de_etapa1"])


class ClimaTest(unittest.TestCase):
    def test_proxima_semana_es_lunes_a_domingo_siguiente(self):
        self.assertEqual(clima.proxima_semana(date(2026, 11, 29)), (date(2026, 11, 30), date(2026, 12, 6)))
        self.assertEqual(clima.proxima_semana(date(2026, 11, 30)), (date(2026, 12, 7), date(2026, 12, 13)))

    def test_extrae_el_json_de_una_respuesta_con_instrucciones(self):
        datos = {"weather_data": [{"time": "2026-11-30T00:00", "temperature_c": 20.0, "precipitation_mm": 1.5}]}
        texto = "Please analyze {no es json} lo siguiente:\n" + json.dumps(datos) + "\nFin."
        self.assertEqual(clima._extraer_json(texto), datos)
        with self.assertRaises(ValueError):
            clima._extraer_json("sin datos")

    def test_resume_horas_en_dias_y_semana(self):
        horas = [{"time": f"2026-11-30T{h:02d}:00", "temperature_c": 10.0 + h, "precipitation_mm": 1.0} for h in range(24)]
        horas += [{"time": f"2026-12-01T{h:02d}:00", "temperature_c": 20.0, "precipitation_mm": 0.0} for h in range(24)]
        dias = clima._resumir_por_dia(horas)
        self.assertEqual(len(dias), 2)
        self.assertEqual(float(dias["lluvia_mm"].sum()), 24.0)
        self.assertEqual(float(dias["temperatura_max_c"].iloc[0]), 33.0)

    def test_si_el_mcp_falla_usa_el_csv_y_lo_informa(self):
        with patch.object(clima, "_desde_mcp", side_effect=ConnectionError("sin red")):
            r = clima.pronostico_semanal("Cuyo", date(2026, 11, 29))
        self.assertIn("pronostico_clima.csv", r["fuente"])
        self.assertIn("ConnectionError", r["fuente"])
        self.assertEqual(r["ciudad"], "Mendoza")

    def test_region_desconocida(self):
        self.assertIn("error", clima.pronostico_semanal("Mordor"))


class VentasTest(unittest.TestCase):
    def test_cobre_alto_baja_aires_y_electro_y_no_mueve_cocina(self):
        r = pv.simular_escenario_ventas.invoke({"variable": "precio_cobre_usd_ton", "cambio": 20})["por_categoria"]
        self.assertLess(r["Aires acondicionados"]["variacion_porcentual"], -15)
        self.assertLess(r["Electro"]["variacion_porcentual"], -15)
        self.assertLess(abs(r["Cocina"]["variacion_porcentual"]), 5)

    def test_calor_sube_aires_y_baja_calefaccion(self):
        r = pv.simular_escenario_ventas.invoke({"variable": "temperatura_media_c", "cambio": 3, "tipo": "absoluto"})["por_categoria"]
        self.assertGreater(r["Aires acondicionados"]["variacion_porcentual"], 0)
        self.assertLess(r["Calefacción"]["variacion_porcentual"], 0)

    def test_filtro_por_categoria_y_region(self):
        r = pv.simular_escenario_ventas.invoke({"variable": "precio_cobre_usd_ton", "cambio": 10,
                                                "categoria": "Electro", "region": "AMBA"})
        self.assertEqual(list(r["por_categoria"]), ["Electro"])

    def test_pronostico_usa_el_clima_del_mcp_y_declara_el_supuesto_del_cobre(self):
        falso = {"region": "Cuyo", "desde": "2026-11-30", "hasta": "2026-12-06", "temperatura_media_c": 25.0,
                 "lluvia_mm": 5.0, "fuente": "server MCP de clima (simulado)"}
        with patch.object(clima, "pronostico_semanal", return_value=falso):
            r = pv.pronosticar_ventas_proxima_semana.invoke({"region": "Cuyo", "categoria": "Aires acondicionados"})
        self.assertEqual(list(r["unidades_esperadas"]), ["Aires acondicionados"])
        self.assertIn("cobre", r["supuestos"])
        self.assertEqual(r["clima_usado"]["fuente"], "server MCP de clima (simulado)")
        frio = {**falso, "temperatura_media_c": 5.0}
        with patch.object(clima, "pronostico_semanal", return_value=frio):
            r2 = pv.pronosticar_ventas_proxima_semana.invoke({"region": "Cuyo", "categoria": "Aires acondicionados"})
        self.assertGreater(r["total_unidades"], r2["total_unidades"])


class BasesSqliteTest(unittest.TestCase):
    def consulta(self, area, sql):
        from sqlalchemy import text
        with db.crear_engine(area).connect() as conexion:
            return conexion.execute(text(sql)).fetchall()

    def test_las_bases_se_arman_desde_los_csv(self):
        self.assertEqual(self.consulta("rrhh", "select count(*) from empleados")[0][0], 2000)
        self.assertEqual(self.consulta("supply", "select count(*) from ventas")[0][0], 7200)

    def test_la_semana_se_filtra_por_anio_con_strftime(self):
        filas = self.consulta("supply", "select count(distinct semana) from ventas where strftime('%Y', semana) = '2025'")
        self.assertIn(filas[0][0], (52, 53))

    def test_las_bases_rechazan_escrituras(self):
        from sqlalchemy.exc import OperationalError
        for area, tabla in (("rrhh", "empleados"), ("supply", "ventas")):
            for sql in (f"delete from {tabla}", f"drop table {tabla}", "create table x (a int)"):
                with self.subTest(area=area, sql=sql), self.assertRaises(OperationalError):
                    from sqlalchemy import text
                    with db.crear_engine(area).begin() as conexion:
                        conexion.execute(text(sql))
        self.assertEqual(self.consulta("rrhh", "select count(*) from empleados")[0][0], 2000)

    def test_cada_area_ve_solo_sus_tablas(self):
        from sqlalchemy import inspect
        self.assertEqual(inspect(db.crear_engine("rrhh")).get_table_names(), ["empleados"])
        self.assertEqual(inspect(db.crear_engine("supply")).get_table_names(), ["ventas"])

    def test_el_agente_sql_solo_recibe_la_tool_que_ejecuta_consultas(self):
        import sql_empleados
        import sql_ventas
        self.assertEqual(sql_empleados.TABLAS_PERMITIDAS, ["empleados"])
        self.assertEqual(sql_ventas.TABLAS_PERMITIDAS, ["ventas"])


class AppTest_(unittest.TestCase):
    def test_app_muestra_respuesta_y_detalle_con_orquestador_simulado(self):
        from streamlit.testing.v1 import AppTest

        falso = {"respuesta": "Respuesta simulada", "detalle": [{"titulo": "Tiempo de respuesta", "contenido": "Total: 0.1 s"}]}
        with patch.object(agentes, "responder", return_value=falso):
            app = AppTest.from_file(str(BASE / "etapa2" / "main.py"), default_timeout=30).run()
            self.assertFalse(app.exception)
            self.assertEqual(len(app.chat_input), 1)
            app.chat_input[0].set_value("hola").run()
        self.assertFalse(app.exception)
        self.assertIn("Respuesta simulada", [m.value for m in app.markdown])


if __name__ == "__main__":
    unittest.main()
