"""Contratos de evidencia, sin API ni evaluación semántica simulada."""
from pathlib import Path
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "etapa1"))
from evidencia import catalogar_fuentes, comprobar_citas, comprobar_contacto


class EvidenciaTest(unittest.TestCase):
    def setUp(self):
        self.brief = {"pedido": "Descuento del 15 % en Cocina.",
                      "reglas_aplicables": {"obligatorias": ["Voz cálida.\nUsá voseo."], "contexto": []},
                      "legales_revision": ["No acumulable con otras promociones."],
                      "historial": [{"fecha": "2026-10-23", "titulo": "Recuperación",
                                     "texto": "Cupón del 10 % en tu próxima compra."}],
                      "estrategia": {"enfoque": "Inventar código FALSO"}}
        self.fuentes = catalogar_fuentes(self.brief)

    def item(self, tipo, cita, resultado="respaldado"):
        clave = next(k for k, v in self.fuentes.items() if v["tipo"] == tipo)
        return {"dato": "Dato evaluado", "aspecto": "beneficio", "fuente_id": clave, "evidencia": cita, "resultado": resultado}

    def test_catalogo_excluye_decisiones_y_tiene_ids_estables(self):
        textos = [v["texto"] for v in self.fuentes.values()]
        self.assertNotIn("Inventar código FALSO", textos)
        otro = {**self.brief, "reglas_aplicables": {"contexto": [], "obligatorias": ["Voz cálida.\nUsá voseo."]}}
        self.assertEqual(set(self.fuentes), set(catalogar_fuentes(otro)))

    def test_cita_valida_tolera_saltos_espacios_unicode_y_no_reescribe_puntuacion(self):
        item = self.item("guia", "Voz ca\u0301lida.  Usá\u00a0voseo.")
        self.assertEqual(comprobar_citas([item], self.fuentes), [])
        item["evidencia"] = "Voz cálida y usá voseo"
        self.assertTrue(comprobar_citas([item], self.fuentes))

    def test_cita_no_puede_atribuirse_a_otro_documento(self):
        item = self.item("pedido", "Cupón del 10 %")
        self.assertTrue(comprobar_citas([item], self.fuentes))
        item["evidencia"] = ""
        self.assertTrue(comprobar_citas([item], self.fuentes))

    def test_fuente_inexistente_falla_aunque_la_cita_exista_en_otro_lado(self):
        item = self.item("pedido", "Descuento del 15 %")
        item["fuente_id"] = "pieza"
        self.assertTrue(comprobar_citas([item], self.fuentes))

    def test_historial_no_es_fuente_de_autorizacion(self):
        self.assertFalse(any(fuente["tipo"] == "historial" for fuente in self.fuentes.values()))
        self.assertTrue(comprobar_citas([{
            "dato": "Cupón del 10 %", "aspecto": "beneficio", "fuente_id": "historial:abc",
            "evidencia": "Cupón del 10 %", "resultado": "respaldado",
        }], self.fuentes))

    def test_vigencia_explicita_en_pedido_y_marcadores_siguen_validos(self):
        self.brief["pedido"] += " Válido del 01/12 al 15/12."
        self.fuentes = catalogar_fuentes(self.brief)
        item = self.item("pedido", "Válido del 01/12 al 15/12.")
        item["aspecto"] = "vigencia"
        self.assertEqual(comprobar_citas([item], self.fuentes), [])
        item.update(resultado="marcador", fuente_id="", evidencia="", dato="[PENDIENTE: vigencia]")
        self.assertEqual(comprobar_citas([item], self.fuentes), [])

    def test_contacto_exige_frase_presente_solo_cuando_corresponde(self):
        texto = "Hola, {nombre}. Si necesitás ayuda, respondé a este correo."
        frase = "Si necesitás ayuda, respondé a este correo."
        self.assertEqual(comprobar_contacto(True, frase, texto), [])
        for faltante in (None, "", "  ", "Llamanos al teléfono de soporte"):
            self.assertTrue(comprobar_contacto(True, faltante, texto))
        self.assertEqual(comprobar_contacto(False, None, "Anuncio de colección"), [])

    def test_marcadores_no_requieren_fuente_y_sin_respaldo_exige_correccion(self):
        item = {"dato": "[PENDIENTE: código]", "fuente_id": "", "evidencia": "", "resultado": "marcador"}
        self.assertEqual(comprobar_citas([item], self.fuentes), [])
        item.update(dato="CODIGO_FALSO", resultado="sin_respaldo")
        self.assertTrue(comprobar_citas([item], self.fuentes))

    def test_cita_existente_no_prueba_implicacion_semantica(self):
        item = self.item("pedido", "Cocina")
        item["dato"] = "Entrega inmediata"
        # El significado y la cobertura siguen siendo responsabilidad del revisor LLM.
        self.assertEqual(comprobar_citas([item], self.fuentes), [])


if __name__ == "__main__":
    unittest.main()
