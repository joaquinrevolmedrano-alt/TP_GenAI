"""Pronóstico del clima por región para Supply chain (E2-06).

Fuente principal: el server MCP `mcp_weather_server` a través de MultiServerMCPClient.
Sus respuestas son datos hora por hora (cerca de 100.000 caracteres por semana y ciudad), así
que se resumen acá, en código, antes de llegar al LLM. Si el MCP falla se usa
`pronostico_clima.csv` y la respuesta lo informa con el motivo.
"""

import asyncio
import json
import re
import sys
from datetime import date, timedelta
from functools import lru_cache
from pathlib import Path

import pandas as pd
from langchain_mcp_adapters.client import MultiServerMCPClient

CSV_PRONOSTICO = Path(__file__).resolve().parents[1] / "datos" / "etapa2" / "pronostico_clima.csv"
CIUDAD_POR_REGION = {
    "AMBA": "Buenos Aires", "Centro": "Córdoba", "Cuyo": "Mendoza",
    "Litoral": "Rosario", "NOA": "San Miguel de Tucumán", "Patagonia": "Neuquén",
}
TIMEOUT_MCP_S = 60


def proxima_semana(hoy: date | None = None) -> tuple[date, date]:
    """Lunes a domingo de la semana siguiente a `hoy`."""
    hoy = hoy or date.today()
    lunes = hoy + timedelta(days=7 - hoy.weekday())
    return lunes, lunes + timedelta(days=6)


@lru_cache(maxsize=1)
def _tool_pronostico():
    cliente = MultiServerMCPClient({"clima": {
        "command": sys.executable, "args": ["-m", "mcp_weather_server"], "transport": "stdio"}})
    herramientas = asyncio.run(asyncio.wait_for(cliente.get_tools(), TIMEOUT_MCP_S))
    return next(t for t in herramientas if t.name == "get_weather_byDateTimeRange")


def _extraer_json(texto: str) -> dict:
    """La respuesta del server mezcla instrucciones en texto con un JSON: se busca el JSON."""
    decodificador = json.JSONDecoder()
    for coincidencia in re.finditer(r"\{", texto):
        try:
            objeto, _ = decodificador.raw_decode(texto[coincidencia.start():])
        except ValueError:
            continue
        if isinstance(objeto, dict) and "weather_data" in objeto:
            return objeto
    raise ValueError("La respuesta del server de clima no contiene weather_data.")


def _resumir_por_dia(horas: list[dict]) -> pd.DataFrame:
    df = pd.DataFrame(horas)
    df["fecha"] = pd.to_datetime(df["time"]).dt.date
    return (df.groupby("fecha").agg(temperatura_media_c=("temperature_c", "mean"),
                                    temperatura_max_c=("temperature_c", "max"),
                                    temperatura_min_c=("temperature_c", "min"),
                                    lluvia_mm=("precipitation_mm", "sum")).round(1).reset_index())


def _desde_mcp(ciudad: str, inicio: date, fin: date) -> pd.DataFrame:
    respuesta = asyncio.run(asyncio.wait_for(_tool_pronostico().ainvoke(
        {"city": ciudad, "start_date": inicio.isoformat(), "end_date": fin.isoformat()}), TIMEOUT_MCP_S))
    texto = respuesta[0]["text"] if isinstance(respuesta, list) else str(respuesta)
    return _resumir_por_dia(_extraer_json(texto)["weather_data"])


def _desde_csv(region: str) -> pd.DataFrame:
    df = pd.read_csv(CSV_PRONOSTICO, encoding="utf-8")
    df = df[df["region"] == region].drop(columns=["region", "ciudad"])
    return df


def pronostico_semanal(region: str, hoy: date | None = None) -> dict:
    """Pronóstico de la semana próxima para la ciudad principal de la región, resumido.

    Devuelve los días y los dos valores semanales que usa el modelo de ventas: temperatura
    media (promedio de las medias diarias) y lluvia (suma de la semana), más la fuente.
    """
    if region not in CIUDAD_POR_REGION:
        return {"error": f"Región desconocida: {region!r}.", "regiones": list(CIUDAD_POR_REGION)}
    inicio, fin = proxima_semana(hoy)
    ciudad = CIUDAD_POR_REGION[region]
    try:
        dias = _desde_mcp(ciudad, inicio, fin)
        fuente = f"server MCP de clima ({ciudad}, {inicio} a {fin})"
    except Exception as error:  # el motivo se informa: no se disfraza una fuente por otra
        dias = _desde_csv(region)
        fuente = (f"pronostico_clima.csv, porque el MCP falló ({type(error).__name__}: "
                  f"{str(error)[:120]}); sus fechas son las del archivo")
    return {
        "region": region, "ciudad": ciudad, "fuente": fuente,
        "desde": str(dias["fecha"].iloc[0]), "hasta": str(dias["fecha"].iloc[-1]),
        "temperatura_media_c": round(float(dias["temperatura_media_c"].mean()), 1),
        "temperatura_max_c": round(float(dias["temperatura_max_c"].max()), 1),
        "temperatura_min_c": round(float(dias["temperatura_min_c"].min()), 1),
        "lluvia_mm": round(float(dias["lluvia_mm"].sum()), 1),
        "dias": [{k: (str(v) if k == "fecha" else float(v)) for k, v in fila.items()}
                 for fila in dias.to_dict("records")],
    }
