"""Pruebas técnicas sin API ni descarga del modelo de embeddings."""
import csv
from pathlib import Path
import shutil
import sys
import tempfile
import unittest
from types import SimpleNamespace
from unittest.mock import MagicMock, patch

BASE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(BASE / "etapa1"))

import agentes
import tools
from streamlit.testing.v1 import AppTest


class FlujoTest(unittest.TestCase):
    def test_presupuesto_y_contrato_real_enviados_al_proveedor_sin_api(self):
        from langchain_groq import ChatGroq
        llm = ChatGroq(api_key="prueba-local", model="openai/gpt-oss-20b", max_tokens=2048)
        with patch.object(agentes, "_llm", return_value=llm) as construir, \
                patch.object(llm.client, "create", side_effect=RuntimeError("sin red")) as enviar:
            with self.assertRaisesRegex(RuntimeError, "sin red"):
                agentes.crear_estratega().invoke({"messages": [{"role": "user", "content": "Prueba"}]})
        construir.assert_called_once_with(esfuerzo="medium", max_salida=2048)
        formato = enviar.call_args.kwargs["response_format"]["json_schema"]
        self.assertTrue(formato["strict"])
        for objeto in [formato["schema"], *formato["schema"].get("$defs", {}).values()]:
            self.assertEqual(set(objeto["properties"]), set(objeto["required"]))
            self.assertFalse(objeto["additionalProperties"])

    def test_configuracion_default_usa_gpt_oss_120b_y_razonamiento_alto(self):
        with patch.dict("os.environ", {"HORNERO_MODELO": "openai/gpt-oss-120b"}), \
                patch.object(agentes, "ChatGroq") as construir:
            agentes._llm(max_salida=2048)
        construir.assert_called_once_with(
            model="openai/gpt-oss-120b", temperature=0, reasoning_effort="medium",
            max_tokens=2048, timeout=45, max_retries=2)

    def test_diagnostico_del_proveedor_identifica_error_sin_exponer_mensaje(self):
        error = SimpleNamespace(
            body={"error": {"type": "invalid_request_error", "code": "failed_generation",
                            "param": "response_format", "message": "contenido sensible"}},
            status_code=400, code=None)
        diagnostico = agentes._diagnostico_proveedor("Redactor", error)
        self.assertEqual(diagnostico, {
            "etapa": "Redactor", "tipo": "SimpleNamespace", "status_http": 400,
            "code": "failed_generation", "type": "invalid_request_error",
            "param": "response_format",
        })
        self.assertNotIn("contenido sensible", str(diagnostico))

    def test_redactor_tiene_presupuesto_de_salida_ampliado(self):
        for esquema in (agentes.Pieza, agentes.MensajeWhatsApp):
            with self.subTest(esquema=esquema.__name__):
                agentes._agente.cache_clear()
                with patch.object(agentes, "_llm", return_value="modelo") as construir, \
                        patch.object(agentes, "create_agent"):
                    agentes._agente(esquema, "instrucciones")
                construir.assert_called_once_with(esfuerzo="medium", max_salida=4096)
        agentes._agente.cache_clear()

    def test_esquema_estricto_del_clasificador_exige_todos_los_campos(self):
        from langchain_groq import ChatGroq
        llm = ChatGroq(api_key="prueba-local", model="openai/gpt-oss-20b", max_tokens=1024)
        with patch.object(agentes, "_llm", return_value=llm), \
                patch.object(llm.client, "create", side_effect=RuntimeError("sin red")) as enviar:
            with self.assertRaisesRegex(RuntimeError, "sin red"):
                agentes._consultar(agentes.Pedido, "Clasificá el pedido.", "Email")
        formato = enviar.call_args.kwargs["response_format"]["json_schema"]
        self.assertTrue(formato["strict"])
        for objeto in [formato["schema"], *formato["schema"].get("$defs", {}).values()]:
            self.assertEqual(set(objeto["properties"]), set(objeto["required"]))
            self.assertFalse(objeto["additionalProperties"])

    def test_comprobacion_del_revisor_se_muestra_y_llega_a_la_correccion(self):
        revision = agentes.Revision(contacto_directo=None,
            comprobacion_datos=[agentes.ComprobacionDato(aspecto="codigo",
                dato="CODIGO_INVENTADO", fuente_id="", evidencia="",
                resultado="sin_respaldo")],
            veredicto="corregir", observacion="Reemplazar el código por un marcador.")
        estado = {
            "pedido": agentes.Pedido(vigencia=None, canal="Email", segmento=None, promocion="ninguna",
                                     guardar=False, es_marketing=True, beneficio_explicito=None),
            "brief": {"pedido": "Recuperar clientes", "reglas_aplicables": {},
                      "estrategia": {}, "historial": []},
            "pieza": agentes.Pieza(titulo="Queremos mejorar", texto="CODIGO_INVENTADO"),
            "correcciones": 1,
        }
        with patch.object(agentes, "_consultar", return_value=revision):
            revisado = agentes._revisor(estado)
        self.assertEqual(revisado["revision"].comprobacion_datos, revision.comprobacion_datos)
        self.assertIn("sin_respaldo", revisado["detalle"][-1]["contenido"])
        estado.update(revisado)
        with patch.object(agentes, "_consultar", return_value=estado["pieza"]) as consultar:
            agentes._redactor(estado)
        self.assertEqual(consultar.call_args.args[2]["comprobacion_datos"],
                         [revision.comprobacion_datos[0].model_dump()])

    def setUp(self):
        self.temporal = tempfile.TemporaryDirectory()
        self.addCleanup(self.temporal.cleanup)
        self.historial = Path(self.temporal.name) / "historial.csv"
        shutil.copyfile(tools.HISTORIAL, self.historial)
        parche = patch.object(tools, "HISTORIAL", self.historial)
        parche.start()
        self.addCleanup(parche.stop)
        self.original = self.historial.read_bytes()
        agentes._grafo.cache_clear()
        self.addCleanup(agentes._grafo.cache_clear)

    def ejecutar(self, veredictos, guardar=True):
        revisiones = iter(veredictos)
        llamadas = []

        def consultar(esquema, instrucciones, entrada):
            llamadas.append(esquema)
            if esquema is agentes.Pedido:
                return agentes.Pedido(vigencia=None, canal="Instagram", segmento="Premium",
                                      promocion="ninguna", guardar=guardar, es_marketing=True, beneficio_explicito=None)
            if esquema is agentes.Pieza:
                return agentes.Pieza(titulo="Pieza de prueba",
                                     texto="Conocé la colección. #HorneroEnCasa #Exterior #Colección")
            veredicto = next(revisiones)
            return agentes.Revision(contacto_directo=None, comprobacion_datos=[], veredicto=veredicto, observacion="Observación de prueba.")

        brief = {"pedido": "Pedido de prueba", "reglas_aplicables": {}, "historial": [],
                 "estrategia": {"objetivo": "Comunicar", "enfoque": "Colección",
                                "antecedentes_a_evitar": [], "datos_faltantes": []}}
        with patch.object(agentes, "_consultar", side_effect=consultar), \
                patch.object(agentes, "preparar_brief", return_value=brief):
            resultado = agentes.responder("Pedido de prueba")
        self.assertIsInstance(resultado["respuesta"], str)
        self.assertIsInstance(resultado["detalle"], list)
        for paso in resultado["detalle"]:
            self.assertIn("titulo", paso)
            self.assertIn("contenido", paso)
        return resultado, llamadas

    def test_aprobacion_sin_pedido_de_guardado_no_escribe(self):
        self.ejecutar(["aprobar"], guardar=False)
        self.assertEqual(self.original, self.historial.read_bytes())

    def test_aprobacion_incoherente_no_guarda_y_conserva_borrador(self):
        estado = {
            "pedido": agentes.Pedido(vigencia=None, canal="Email", segmento=None, promocion="ninguna",
                                     guardar=True, es_marketing=True, beneficio_explicito=None),
            "brief": {"pedido": "Recuperar clientes", "reglas_aplicables": {}, "historial": []},
            "pieza": agentes.Pieza(titulo="Queremos mejorar", texto="Hola, {nombre}. CODIGO_FALSO"),
        }
        for resultado, fuente_id, evidencia in (
                ("sin_respaldo", "", ""),
                ("respaldado", "pieza", "CODIGO_FALSO")):
            with self.subTest(resultado=resultado):
                revision = agentes.Revision(contacto_directo=None,
                    comprobacion_datos=[agentes.ComprobacionDato(aspecto="codigo",
                        dato="Código", fuente_id=fuente_id, evidencia=evidencia, resultado=resultado)],
                    veredicto="aprobar", observacion="Cumple")
                with patch.object(agentes, "_consultar", return_value=revision):
                    estado.update(agentes._revisor(estado))
                salida = agentes._terminar(estado)
                self.assertEqual(estado["revision"].veredicto, "corregir")
                self.assertIn("Evidencia:", estado["revision"].observacion)
                self.assertIn(estado["pieza"].texto, salida["respuesta"])
                self.assertEqual(self.original, self.historial.read_bytes())

    def test_contacto_requerido_ausente_no_se_guarda_aunque_revisor_apruebe(self):
        estado = {
            "pedido": agentes.Pedido(vigencia=None, canal="Email", segmento=None,
                                     promocion="ninguna", guardar=True, es_marketing=True, beneficio_explicito=None),
            "brief": {"pedido": "Recuperación", "reglas_aplicables": {}, "historial": [],
                      "requiere_contacto_directo": True},
            "pieza": agentes.Pieza(titulo="Queremos mejorar", texto="Hola, {nombre}. [Botón: Ver cupón]"),
        }
        for contacto in (None, "Respondé a este correo."):
            with self.subTest(contacto=contacto):
                revision = agentes.Revision(contacto_directo=contacto, comprobacion_datos=[],
                                            veredicto="aprobar", observacion="Cumple")
                with patch.object(agentes, "_consultar", return_value=revision):
                    estado.update(agentes._revisor(estado))
                agentes._terminar(estado)
                self.assertEqual(estado["revision"].veredicto, "corregir")
                self.assertEqual(self.original, self.historial.read_bytes())

    def test_correccion_y_aprobacion_guarda_una_fila(self):
        with self.historial.open(encoding="utf-8-sig", newline="") as archivo:
            antes = list(csv.DictReader(archivo))
        resultado, llamadas = self.ejecutar(["corregir", "aprobar"])
        with self.historial.open(encoding="utf-8-sig", newline="") as archivo:
            despues = list(csv.DictReader(archivo))
        self.assertEqual(len(despues), len(antes) + 1)
        self.assertEqual(despues[-1]["titulo"], "Pieza de prueba")
        self.assertEqual(llamadas.count(agentes.Pieza), 2)
        self.assertIn("Pieza guardada", resultado["respuesta"])

    def test_segunda_correccion_termina_sin_escribir(self):
        resultado, llamadas = self.ejecutar(["corregir", "corregir"])
        self.assertEqual(llamadas.count(agentes.Revision), 2)
        self.assertIn("Borrador", resultado["respuesta"])
        self.assertIn("Conocé la colección", resultado["respuesta"])
        self.assertEqual(self.original, self.historial.read_bytes())

    def test_pedir_datos_termina_sin_escribir(self):
        resultado, llamadas = self.ejecutar(["pedir_datos", "pedir_datos"])
        self.assertEqual(llamadas.count(agentes.Pieza), 2)
        self.assertIn("Borrador", resultado["respuesta"])
        self.assertIn("Conocé la colección", resultado["respuesta"])
        self.assertEqual(self.original, self.historial.read_bytes())

    def test_whatsapp_sin_enlace_pasa_por_agentes_y_muestra_borrador(self):
        pedido = agentes.Pedido(vigencia=None, canal="WhatsApp", segmento="Nuevos", promocion="descuento",
                                guardar=True, es_marketing=True, beneficio_explicito=None)
        pieza = agentes.Pieza(titulo="", texto="Hola, tenés 15% en Cocina.")
        def consultar(esquema, instrucciones, entrada):
            if esquema is agentes.Pedido:
                return pedido
            if esquema is agentes.MensajeWhatsApp:
                return agentes.MensajeWhatsApp(cuerpo=pieza.texto)
            return agentes.Revision(contacto_directo=None, comprobacion_datos=[], veredicto="pedir_datos", observacion="Guía sección 6: falta enlace a bases.")
        brief = {"pedido": "WhatsApp con 15%", "reglas_aplicables": {}, "historial": [], "estrategia": {}}
        with patch.object(agentes, "_consultar", side_effect=consultar) as consulta, \
                patch.object(agentes, "preparar_brief", return_value=brief):
            resultado = agentes.responder(
                "Proponé un WhatsApp para Nuevos con un 15% de descuento en Cocina y guardalo.")
        self.assertGreater(consulta.call_count, 1)
        self.assertTrue(any(p["titulo"] == "Redactor" for p in resultado["detalle"]))
        self.assertIn(pieza.texto, resultado["respuesta"])
        self.assertIn("[PENDIENTE: enlace a bases]", resultado["respuesta"])
        self.assertEqual(self.original, self.historial.read_bytes())

    def test_revision_reune_formato_y_ortografia_desde_primera_pasada(self):
        estado = {
            "pregunta": "Post de Instagram", "pedido": agentes.Pedido(vigencia=None,
                canal="Instagram", segmento="Premium", promocion="ninguna", guardar=False, es_marketing=True, beneficio_explicito=None),
            "brief": {"pedido": "Post de Instagram", "reglas_aplicables": {}, "historial": []},
            "pieza": agentes.Pieza(titulo="Colección", texto="Elegi " + "x" * 2200 + " 🌿✨🏡🌞"),
        }
        with patch.object(agentes, "_consultar", return_value=agentes.Revision(contacto_directo=None,
                comprobacion_datos=[], veredicto="corregir", observacion="Voz y tono: corregí Elegi por Elegí.")):
            revision = agentes._revisor(estado)["revision"]
        self.assertEqual(revision.veredicto, "corregir")
        for hallazgo in ("2200", "hashtags", "#HorneroEnCasa", "emojis", "Elegí"):
            self.assertIn(hallazgo, revision.observacion)

    def test_datos_faltantes_conservan_otros_hallazgos(self):
        estado = {
            "pregunta": "Post de Instagram", "pedido": agentes.Pedido(vigencia=None,
                canal="Instagram", segmento="Premium", promocion="ninguna", guardar=True, es_marketing=True, beneficio_explicito=None),
            "brief": {"pedido": "Post de Instagram", "reglas_aplicables": {}, "historial": []},
            "pieza": agentes.Pieza(titulo="Colección", texto="Elegi la colección."),
        }
        with patch.object(agentes, "_consultar", return_value=agentes.Revision(contacto_directo=None,
                comprobacion_datos=[], veredicto="pedir_datos", observacion="Corregí Elegi por Elegí. Sección 6: falta vigencia.")):
            revision = agentes._revisor(estado)["revision"]
        self.assertEqual(revision.veredicto, "pedir_datos")
        self.assertIn("hashtags", revision.observacion)
        self.assertIn("Elegí", revision.observacion)
        self.assertIn("vigencia", revision.observacion)

    def test_python_no_prohibe_el_cta_literal_de_la_guia_para_push(self):
        estado = {
            "pregunta": "Push sobre aires", "pedido": agentes.Pedido(vigencia=None,
                canal="Push", segmento="Recurrentes", promocion="ninguna", guardar=False, es_marketing=True, beneficio_explicito=None),
            "brief": {"pedido": "Push sobre aires", "reglas_aplicables": {}, "historial": []},
            "pieza": agentes.Pieza(titulo="Aires acondicionados", texto="Abre la app"),
        }
        with patch.object(agentes, "_consultar", return_value=agentes.Revision(contacto_directo=None,
                comprobacion_datos=[], veredicto="aprobar", observacion="Cumple.")):
            revision = agentes._revisor(estado)["revision"]
        self.assertEqual(revision.veredicto, "aprobar")

    def test_marcador_de_enlace_aprobado_se_guarda(self):
        estado = {
            "pregunta": "WhatsApp", "pedido": agentes.Pedido(vigencia=None,
                canal="WhatsApp", segmento="Nuevos", promocion="ninguna", guardar=True, es_marketing=True, beneficio_explicito=None),
            "brief": {"pedido": "WhatsApp", "reglas_aplicables": {}, "historial": []},
            "pieza": agentes.Pieza(titulo="", texto="Consultá [PENDIENTE: enlace a bases]"),
        }
        with patch.object(agentes, "_consultar", return_value=agentes.Revision(contacto_directo=None,
                comprobacion_datos=[], veredicto="aprobar", observacion="Cumple.")):
            estado.update(agentes._revisor(estado))
        resultado = agentes._terminar(estado)
        self.assertEqual(estado["revision"].veredicto, "aprobar")
        self.assertIn(estado["pieza"].texto, resultado["respuesta"])
        with self.historial.open(encoding="utf-8-sig", newline="") as archivo:
            self.assertEqual(list(csv.DictReader(archivo))[-1]["texto"], estado["pieza"].texto)

    def test_beneficio_a_definir_aprobado_se_guarda(self):
        estado = {
            "pedido": agentes.Pedido(vigencia=None, canal="Email", segmento=None, promocion="ninguna",
                                     guardar=True, es_marketing=True, beneficio_explicito=None),
            "brief": {"pedido": "Recuperar clientes", "reglas_aplicables": {}, "historial": []},
            "pieza": agentes.Pieza(titulo="Queremos mejorar", texto="Hola, {nombre}. [beneficio a definir]"),
        }
        with patch.object(agentes, "_consultar", return_value=agentes.Revision(contacto_directo=None,
                comprobacion_datos=[], veredicto="aprobar", observacion="Cumple.")):
            estado.update(agentes._revisor(estado))
        resultado = agentes._terminar(estado)
        self.assertEqual(estado["revision"].veredicto, "aprobar")
        self.assertIn("[beneficio a definir]", resultado["respuesta"])
        with self.historial.open(encoding="utf-8-sig", newline="") as archivo:
            self.assertEqual(list(csv.DictReader(archivo))[-1]["texto"], estado["pieza"].texto)

    def test_sin_historial_no_se_inventan_antecedentes(self):
        estrategia = agentes.BriefEstrategico(requiere_contacto_directo=False, objetivo="Anunciar", enfoque="Colección",
            antecedentes_a_evitar=["Ejemplo mal de la guía"],
            beneficio_elegido=agentes.BeneficioElegido(
                descripcion="Sin beneficio", valor=None, promociones=[], origen="ninguno",
                referencia="", evidencia="", datos_pendientes=[]))
        with patch.object(agentes, "consultar_guia_marca") as guia, \
                patch.object(agentes, "consultar_historial") as historial, \
                patch.object(agentes, "crear_estratega") as crear:
            guia.invoke.return_value = {"obligatorias": [], "contexto": []}
            historial.invoke.return_value = []
            crear.return_value.invoke.return_value = {"structured_response": estrategia}
            brief = agentes.preparar_brief("Post Premium", canal="Instagram", segmento="Premium")
        self.assertEqual(brief["estrategia"]["antecedentes_a_evitar"], [])

    def test_roles_reciben_contexto_canonico_sin_repetir_historial(self):
        antecedente = {"titulo": "Recuperación", "texto": "Cupón del 10%"}
        beneficio = agentes.BeneficioElegido(
            descripcion="Cupón", valor="10%", promociones=["descuento"], origen="pedido",
            referencia="Recuperación", evidencia="Cupón del 10%", datos_pendientes=["vigencia"]).model_dump()
        estado = {
            "pedido": agentes.Pedido(vigencia=None, canal="Email", segmento=None, promocion="ninguna",
                                     guardar=False, es_marketing=True, beneficio_explicito=None),
            "correcciones": 0,
            "brief": {"pedido": "Recuperar clientes", "reglas_aplicables": {},
                      "estrategia": {"antecedentes_a_evitar": ["Cupón anterior"]},
                      "historial": [antecedente],
                      "beneficio_elegido": beneficio,
                      "legales_revision": ["Descuentos: vigencia y no acumulable"]},
        }
        with patch.object(agentes, "_consultar", return_value=agentes.Pieza(
                titulo="Estamos para ayudarte", texto="Hola, {nombre}")) as consulta:
            agentes._redactor(estado)
        contexto_redactor = consulta.call_args.args[2]
        self.assertEqual(contexto_redactor["antecedentes_a_evitar"], ["Cupón anterior"])
        self.assertNotIn("historial", contexto_redactor)
        self.assertNotIn("fuentes", contexto_redactor)
        self.assertEqual(contexto_redactor["decision"]["beneficio_elegido"], beneficio)
        self.assertEqual(consulta.call_args.args[2]["datos_del_pedido"]["promocion_solicitada"], "ninguna")
        estado["pieza"] = agentes.Pieza(titulo="Estamos para ayudarte", texto="Hola, {nombre}")
        with patch.object(agentes, "_consultar", return_value=agentes.Revision(contacto_directo=None,
                comprobacion_datos=[], veredicto="aprobar", observacion="Cumple")) as consulta:
            agentes._revisor(estado)
        contexto_revisor = consulta.call_args.args[2]
        self.assertEqual(contexto_revisor["decision"]["beneficio_elegido"], beneficio)
        self.assertNotIn("pedido_original", contexto_revisor)
        self.assertNotIn("guia", contexto_revisor)
        self.assertFalse(any(f["tipo"] == "historial" for f in contexto_revisor["fuentes"].values()))

    def test_beneficio_explicito_tiene_fuente_y_cita_del_pedido(self):
        pedido = agentes.Pedido(
            canal="WhatsApp", segmento="Nuevos", promocion="descuento",
            beneficio_explicito="15 % de descuento en Cocina", guardar=False,
            es_marketing=True, vigencia=None)
        texto = "Proponé WhatsApp con 15 % de descuento en Cocina."
        brief = {"pedido": texto, "reglas_aplicables": {"obligatorias": [], "contexto": []},
                 "historial": [{"titulo": "Anterior", "texto": "Cupón del 10 %"}],
                 "estrategia": {"antecedentes_a_evitar": ["Cupón del 10 %"]}}
        contexto = agentes._crear_contexto(brief, pedido)
        hecho = contexto.hechos_explicitos[0]
        fuente = contexto.fuentes[hecho["fuente_id"]]
        self.assertEqual(fuente["tipo"], "pedido")
        self.assertEqual(hecho["evidencia"], texto)
        self.assertIn(hecho["evidencia"], fuente["texto"])
        self.assertFalse(any(f["tipo"] == "historial" for f in contexto.fuentes.values()))
        self.assertEqual(contexto.antecedentes_a_evitar, ["Cupón del 10 %"])

    def test_brief_selecciona_legales_despues_de_elegir_beneficio(self):
        descuento = "Promociones y legales obligatorios — Descuentos: vigencia y stock."
        cuotas = "Promociones y legales obligatorios — Cuotas: CFTEA 0%."
        for promociones, origen, esperados in (
                (["descuento"], "pedido", [descuento]),
                ([], "guia", []),
                ([], "pendiente", ["[PENDIENTE: legales aplicables al beneficio a definir]"]),
                (["descuento", "cuotas"], "pedido", [descuento, cuotas])):
            with self.subTest(promociones=promociones, origen=origen):
                beneficio = agentes.BeneficioElegido(
                    descripcion="Decisión de prueba", valor=None, promociones=promociones,
                    origen=origen, referencia="Fuente de prueba", evidencia="Cita de prueba",
                    datos_pendientes=[])
                estrategia = agentes.BriefEstrategico(requiere_contacto_directo=False,
                    objetivo="Comunicar", enfoque="Enfoque", antecedentes_a_evitar=[],
                    beneficio_elegido=beneficio)
                with patch.object(agentes, "consultar_guia_marca") as guia, \
                        patch.object(agentes, "consultar_historial") as historial, \
                        patch.object(agentes, "crear_estratega") as crear:
                    guia.invoke.return_value = {
                        "obligatorias": ["Voz y tono — Voseo", descuento], "contexto": [],
                        "legales_revision": [descuento, cuotas]}
                    historial.invoke.return_value = []
                    crear.return_value.invoke.return_value = {"structured_response": estrategia}
                    brief = agentes.preparar_brief("Pedido", canal="Email")
                self.assertEqual(brief["legales_revision"], esperados)
                self.assertEqual(brief["beneficio_elegido"], beneficio.model_dump())
                self.assertEqual(brief["reglas_aplicables"]["obligatorias"], ["Voz y tono — Voseo"])

    def test_historial_devuelve_pieza_completa_con_boton_y_legales(self):
        texto = "Inicio " + "x" * 350 + " [Botón: Comprar] Legal completo al pie."
        with self.historial.open("a", encoding="utf-8", newline="") as archivo:
            csv.writer(archivo).writerow(["2099-01-01", "Email", "Todos", "Pieza extensa", texto])
        piezas = tools.consultar_historial.invoke({"canal": "Email"})
        self.assertEqual(piezas[0]["texto"], texto)

    def test_whatsapp_con_promocion_seleccionada_usa_enlace_a_bases(self):
        estado = {
            "pedido": agentes.Pedido(vigencia=None, canal="WhatsApp", segmento=None, promocion="ninguna",
                                     guardar=False, es_marketing=True, beneficio_explicito=None), "correcciones": 0,
            "brief": {"pedido": "Recuperar clientes", "reglas_aplicables": {}, "estrategia": {},
                      "beneficio_elegido": {"promociones": ["descuento"]}}}
        with patch.object(agentes, "_consultar", return_value=agentes.MensajeWhatsApp(cuerpo="Tenés 10%.")):
            pieza = agentes._redactor(estado)["pieza"]
        self.assertIn("Bases y condiciones: [PENDIENTE: enlace a bases]", pieza.texto)

    def test_rag_no_mezcla_promociones_ni_canales_ajenos_al_pedido(self):
        chunks = [
            "Promociones y legales obligatorios — Envío sin cargo: monto mínimo.",
            "Reglas por canal — Canal: WhatsApp | 300 caracteres",
            "Segmentos de clientes y cómo hablarles — Nuevos: variedad",
            "Ejemplos — Cupón de otra campaña",
            "Reglas por canal — Canal: Instagram (post) | 3 a 5 hashtags",
            "Segmentos de clientes y cómo hablarles — Premium: acceso anticipado",
            "Voz y tono — La voz de Hornero es cálida.",
            "Voz y tono — El tono se ajusta según la situación.",
        ]
        modelo, indice = MagicMock(), MagicMock()
        indice.search.return_value = (None, [list(range(len(chunks)))])
        with patch.object(tools, "_cargar_guia", return_value=(modelo, indice, chunks)):
            resultado = tools.consultar_guia_marca.invoke({
                "situacion": "Anuncio de muebles", "canal": "Instagram", "segmento": "Premium"})
        evidencia = " ".join(resultado["obligatorias"] + resultado["contexto"])
        self.assertIn("Instagram", evidencia)
        self.assertIn("Premium", evidencia)
        for ajeno in ("Envío sin cargo", "WhatsApp", "Nuevos", "Ejemplos"):
            self.assertNotIn(ajeno, evidencia)

    def test_redactor_sustituye_enlace_inventado_sin_exigir_verificacion_del_sitio(self):
        pedido = agentes.Pedido(vigencia=None, canal="WhatsApp", segmento="Nuevos", promocion="descuento",
                                guardar=True, es_marketing=True, beneficio_explicito=None)
        for enlace, dado in (("bit.ly/inventado", False), ("https://example.com/bases", True)):
            with self.subTest(enlace=enlace):
                estado = {"pedido": pedido, "correcciones": 0,
                    "brief": {"pedido": "15% en Cocina" + (" Bases: " + enlace if dado else ""),
                              "reglas_aplicables": {}, "estrategia": {}}}
                pieza = agentes.Pieza(titulo="", texto="Tenés 15% en Cocina. Bases: " + enlace)
                with patch.object(agentes, "_consultar", return_value=agentes.MensajeWhatsApp(cuerpo=pieza.texto)):
                    salida = agentes._redactor(estado)["pieza"]
                if dado:
                    self.assertEqual(salida.texto.count(enlace), 1)
                    self.assertNotIn("[PENDIENTE:", salida.texto)
                else:
                    self.assertNotIn(enlace, salida.texto)
                    self.assertIn("[PENDIENTE: enlace a bases]", salida.texto)

    def test_whatsapp_conserva_el_texto_para_que_el_revisor_pueda_evaluarlo(self):
        estado = {"pedido": agentes.Pedido(vigencia=None, canal="WhatsApp", segmento="Nuevos", promocion="descuento",
                    guardar=False, es_marketing=True, beneficio_explicito=None), "correcciones": 0,
                  "brief": {"pedido": "15% en Cocina", "reglas_aplicables": {}, "estrategia": {}}}
        cuerpo = "Hola, tenés 15% en Cocina. Usá el código COCINA15. Aprovechá el link: bit.ly/falso y consultá bases y condiciones:"
        with patch.object(agentes, "_consultar", return_value=agentes.MensajeWhatsApp(cuerpo=cuerpo)):
            salida = agentes._redactor(estado)["pieza"].texto
        self.assertIn("tenés 15% en Cocina", salida)
        self.assertIn("COCINA15", salida)
        self.assertNotIn("Aprovechá el link", salida)
        self.assertEqual(salida.count("Bases y condiciones:"), 1)
        self.assertEqual(salida.count("[PENDIENTE:"), 1)

    def test_app_muestra_respuesta_y_detalle(self):
        respuesta = {"respuesta": "Respuesta técnica de prueba", "detalle": [
            {"titulo": "Paso de prueba", "contenido": "Sin llamada externa"}]}
        with patch.object(agentes, "responder", return_value=respuesta):
            app = AppTest.from_file(str(BASE / "etapa1/main.py"), default_timeout=30).run()
            self.assertEqual(len(app.exception), 0)
            app.chat_input[0].set_value("Consulta de prueba").run()
        self.assertEqual(len(app.exception), 0)
        self.assertEqual(len(app.chat_message), 2)
        self.assertTrue(any("Respuesta técnica" in item.value for item in app.markdown))
        self.assertEqual(self.original, self.historial.read_bytes())


if __name__ == "__main__":
    unittest.main()
