"""Verificación técnica de la Etapa 2. Sin --live no usa Groq ni red; con --live agrega
consultas reales al orquestador (Groq) y al MCP de clima (internet).

Comprueba que las piezas funcionan, no la calidad editorial ni de las respuestas.
Se ejecuta en su propio proceso porque Etapa 1 y Etapa 2 tienen módulos con el mismo nombre.
"""
import argparse
import json
import os
import sys
import time
from datetime import date
from pathlib import Path

BASE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(BASE / "etapa2"))


def ok(texto):
    print(f"OK: {texto}", flush=True)


def verificar_bases():
    import db
    from sqlalchemy import inspect, text
    from sqlalchemy.exc import OperationalError

    for area, tabla, filas in (("rrhh", "empleados", 2000), ("supply", "ventas", 7200)):
        motor = db.crear_engine(area)
        with motor.connect() as conexion:
            assert conexion.execute(text(f"select count(*) from {tabla}")).scalar() == filas
        assert inspect(motor).get_table_names() == [tabla], "El área ve tablas de otra área"
        for sql in (f"delete from {tabla}", f"drop table {tabla}", "create table x (a int)"):
            try:
                with motor.begin() as conexion:
                    conexion.execute(text(sql))
            except OperationalError:
                continue
            raise AssertionError(f"La base de {area} aceptó una escritura: {sql}")
    ok("bases SQLite por área: construidas desde los CSV, aisladas y abiertas en solo lectura")


def verificar_manual():
    import rag_politicas

    fragmentos = rag_politicas.extraer_chunks()
    assert len(fragmentos) == 33, len(fragmentos)
    assert sum(f.startswith("Licencias especiales — Licencia:") for f in fragmentos) == 8
    assert not any("Uso interno" in f for f in fragmentos), "Quedó el pie de página en un fragmento"
    from sentence_transformers import SentenceTransformer

    inicio = time.perf_counter()
    modelo = SentenceTransformer(rag_politicas.MODELO, device="cpu")
    indice, chunks = rag_politicas.abrir_indice(modelo)
    indice2, chunks2 = rag_politicas.abrir_indice(modelo)
    assert chunks == chunks2 and indice.ntotal == indice2.ntotal == len(chunks)
    pregunta = "¿Cuántos días por semana puedo trabajar remoto y cómo pido el reintegro de internet?"
    _, ids = indice.search(modelo.encode([pregunta], normalize_embeddings=True), 4)
    recuperados = " ".join(chunks[i] for i in ids[0])
    assert "1.2 Días de trabajo remoto" in recuperados and "2.1 Gastos de conectividad" in recuperados
    ok(f"manual RRHH: {len(chunks)} fragmentos, índice FAISS guardado y recuperación de las dos "
       f"secciones de la consulta oficial 2 ({time.perf_counter() - inicio:.1f}s)")


def verificar_modelos():
    import attrition
    import prediccion_ventas as ventas

    informe = json.loads((attrition.CARPETA_MODELOS / "attrition_metricas.json").read_text(encoding="utf-8"))
    assert informe["elegido"] == "logistica"
    sim = attrition.simular_escenario.invoke({"variable": "sueldo_vs_mercado_pct", "cambio": 10, "tope": 0})
    assert sim["dejan_de_estar_en_riesgo"] == 118 and sim["pasan_a_estar_en_riesgo"] == 0, sim
    assert "error" in attrition.simular_escenario.invoke(
        {"variable": "sueldo_vs_mercado_pct", "cambio": 10, "tipo": "porcentual"})
    prob = attrition.predecir_renuncia.invoke({"id_empleado": 1001})["probabilidad_renuncia"]
    assert 0 < prob < 1
    ok(f"modelo de attrition: simulación de la consulta oficial 4 = {sim['dejan_de_estar_en_riesgo']} empleados")

    informe = json.loads((ventas.CARPETA_MODELOS / "ventas_metricas.json").read_text(encoding="utf-8"))
    assert informe["elegido"] == "glm_poisson"
    cobre = ventas.simular_escenario_ventas.invoke({"variable": "precio_cobre_usd_ton", "cambio": 20})["por_categoria"]
    assert cobre["Electro"]["variacion_porcentual"] < -15 and cobre["Aires acondicionados"]["variacion_porcentual"] < -15
    ok("modelo de ventas: el cobre +20 % baja Electro y Aires acondicionados")


def verificar_clima(live):
    import clima

    caida = clima._desde_mcp
    clima._desde_mcp = lambda *a, **k: (_ for _ in ()).throw(ConnectionError("simulada"))
    try:
        respaldo = clima.pronostico_semanal("Cuyo", date(2026, 11, 29))
    finally:
        clima._desde_mcp = caida
    assert "pronostico_clima.csv" in respaldo["fuente"] and "ConnectionError" in respaldo["fuente"]
    ok("clima: el respaldo en CSV funciona y declara el motivo")
    if live:
        inicio = time.perf_counter()
        real = clima.pronostico_semanal("Cuyo")
        assert real["fuente"].startswith("server MCP"), real["fuente"]
        assert len(json.dumps(real)) < 5000, "El resumen del clima no se redujo"
        ok(f"clima: server MCP real, {len(real['dias'])} días resumidos en "
           f"{len(json.dumps(real))} caracteres ({time.perf_counter() - inicio:.1f}s)")


def verificar_orquestador_en_vivo():
    from dotenv import load_dotenv

    load_dotenv(BASE.parent / ".env")
    load_dotenv(BASE / ".env")
    assert os.getenv("GROQ_API_KEY"), "Falta GROQ_API_KEY"
    import agentes

    casos = (
        ("fuera de alcance", "¿Quién ganó el Mundial 2022?", None),
        ("RRHH (manual)", "¿Cuántos días por semana puedo trabajar remoto?", "Recursos Humanos"),
        ("Supply (modelo y MCP)", "¿Cuántos aires acondicionados esperamos vender la semana que viene "
                                  "en Cuyo según el pronóstico?", "Supply chain"),
    )
    for nombre, pregunta, area in casos:
        inicio = time.perf_counter()
        salida = agentes.responder(pregunta)
        assert isinstance(salida["respuesta"], str) and salida["respuesta"].strip()
        assert all(set(p) == {"titulo", "contenido"} for p in salida["detalle"])
        titulos = [p["titulo"] for p in salida["detalle"]]
        assert titulos[-1] == "Tiempo de respuesta", titulos
        if area is None:
            assert salida["respuesta"] == agentes.RECHAZO
        else:
            assert area in salida["detalle"][0]["contenido"], salida["detalle"][0]["contenido"]
        ok(f"orquestador real, {nombre}: contrato y ruta correctos ({time.perf_counter() - inicio:.1f}s); "
           "sin evaluación del contenido")


def verificar(live):
    verificar_bases()
    verificar_manual()
    verificar_modelos()
    verificar_clima(live)
    if live:
        verificar_orquestador_en_vivo()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--live", action="store_true", help="Incluir Groq y el MCP de clima reales")
    args = parser.parse_args()
    try:
        verificar(args.live)
    except Exception as error:
        print(f"FALLO: {type(error).__name__}: {error}", file=sys.stderr)
        sys.exit(1)
