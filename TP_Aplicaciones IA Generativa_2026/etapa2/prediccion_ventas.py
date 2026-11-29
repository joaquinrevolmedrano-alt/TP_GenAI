"""Tools del modelo de ventas: predecir, interpretar, simular y pronosticar (E2-04, E2-06)."""

import json
from functools import lru_cache
from typing import Literal

import joblib
import pandas as pd
from langchain_core.tools import tool

import clima
from modelo_ventas import VARIABLES, cargar_ventas
from entrenar_ventas import CARPETA_MODELOS

SEMANAS_BASE = 52
Categoria = Literal["Aires acondicionados", "Calefacción", "Cocina", "Electro", "Jardín", "Muebles"]
Region = Literal["AMBA", "Centro", "Cuyo", "Litoral", "NOA", "Patagonia"]
VariableClima = Literal["temperatura_media_c", "lluvia_mm", "precio_cobre_usd_ton"]


@lru_cache(maxsize=1)
def _estado():
    ruta = CARPETA_MODELOS / "ventas.joblib"
    if not ruta.exists():
        raise FileNotFoundError("Falta el modelo: ejecutar python etapa2/entrenar_ventas.py")
    return joblib.load(ruta), cargar_ventas()


def _base(semanas: int = SEMANAS_BASE) -> pd.DataFrame:
    """Condiciones de las últimas `semanas` semanas del histórico."""
    _, df = _estado()
    ultimas = sorted(df["semana"].unique())[-semanas:]
    return df[df["semana"].isin(ultimas)].copy()


def _predecir(X: pd.DataFrame):
    guardado, _ = _estado()
    return guardado["pipeline"].predict(X[VARIABLES])


def _aplicar(serie: pd.Series, cambio: float, tipo: str) -> pd.Series:
    nuevo = serie * (1 + cambio / 100) if tipo == "porcentual" else serie + cambio
    return nuevo.clip(lower=0) if serie.name == "lluvia_mm" else nuevo


def _filtrar(df: pd.DataFrame, categoria, region) -> pd.DataFrame:
    if categoria:
        df = df[df["categoria"] == categoria]
    if region:
        df = df[df["region"] == region]
    return df


@tool
def predecir_ventas(categoria: Categoria, region: Region, temperatura_media_c: float,
                    lluvia_mm: float, precio_cobre_usd_ton: float) -> dict:
    """Unidades que el modelo espera vender en UNA semana para una categoría y una región,
    dadas la temperatura media (°C), la lluvia total de la semana (mm) y el precio del cobre
    (USD por tonelada). Usala cuando ya tenés los valores del clima y del cobre."""
    entrada = pd.DataFrame([{"categoria": categoria, "region": region,
                             "temperatura_media_c": temperatura_media_c, "lluvia_mm": lluvia_mm,
                             "precio_cobre_usd_ton": precio_cobre_usd_ton}])
    return {"categoria": categoria, "region": region,
            "unidades_esperadas_por_semana": round(float(_predecir(entrada)[0]), 1),
            "supuestos": {"temperatura_media_c": temperatura_media_c, "lluvia_mm": lluvia_mm,
                          "precio_cobre_usd_ton": precio_cobre_usd_ton}}


@tool
def interpretar_modelo_ventas() -> dict:
    """Explica cuánto y en qué sentido pesan el clima y el cobre en las ventas de cada
    categoría. Para cada categoría devuelve el cambio porcentual de las ventas ante +1 °C de
    temperatura, +10 mm de lluvia semanal y +10 % del precio del cobre, medido con el modelo
    sobre las condiciones de las últimas 52 semanas. Úsala para '¿cuánto pesa cada factor?'."""
    guardado, _ = _estado()
    base = _base()
    antes = base.assign(prediccion=_predecir(base)).groupby("categoria")["prediccion"].sum()
    cambios = {"temperatura_media_c": (1.0, "absoluto", "por +1 °C"),
               "lluvia_mm": (10.0, "absoluto", "por +10 mm"),
               "precio_cobre_usd_ton": (10.0, "porcentual", "por +10 % del cobre")}
    efectos = {}
    for variable, (valor, tipo, etiqueta) in cambios.items():
        modificado = base.copy()
        modificado[variable] = _aplicar(base[variable], valor, tipo)
        despues = modificado.assign(prediccion=_predecir(modificado)).groupby("categoria")["prediccion"].sum()
        for categoria in antes.index:
            efectos.setdefault(categoria, {})[etiqueta] = round(float((despues[categoria] / antes[categoria] - 1) * 100), 1)
    informe = json.loads((CARPETA_MODELOS / "ventas_metricas.json").read_text(encoding="utf-8"))
    return {"modelo": guardado["tipo"],
            "wape_validacion_temporal": round(informe["candidatos"][guardado["tipo"]]["wape_cv"], 3),
            "efecto_porcentual_en_las_ventas_por_categoria": efectos,
            "nota": "Asociaciones aprendidas del histórico (cada fila es el cambio porcentual de las "
                    "unidades vendidas), no efectos causales garantizados."}


@tool
def simular_escenario_ventas(variable: VariableClima, cambio: float,
                             tipo: Literal["absoluto", "porcentual"] = "porcentual",
                             categoria: Categoria | None = None, region: Region | None = None) -> dict:
    """Simula cambiar una variable y compara las ventas esperadas antes y después. 'cambio' se
    suma a la variable (tipo 'absoluto', en sus unidades) o se aplica como porcentaje (tipo
    'porcentual'). Ejemplos: cobre +20 % es variable='precio_cobre_usd_ton', cambio=20,
    tipo='porcentual'; +3 °C es variable='temperatura_media_c', cambio=3, tipo='absoluto'.
    Con categoria y/o region se limita el resultado; sin ellas devuelve todas las categorías.
    Compara sobre las condiciones de las últimas 52 semanas del histórico y devuelve, por
    categoría, las unidades semanales promedio antes y después y la variación."""
    base = _filtrar(_base(), categoria, region)
    if base.empty:
        return {"error": "No hay datos para ese filtro."}
    escenario = base.copy()
    escenario[variable] = _aplicar(base[variable], cambio, tipo)
    base = base.assign(prediccion=_predecir(base))
    escenario = escenario.assign(prediccion=_predecir(escenario))
    semanas = base["semana"].nunique()
    filas = {}
    for c, g in base.groupby("categoria"):
        antes = float(g["prediccion"].sum()) / semanas
        despues = float(escenario.loc[g.index, "prediccion"].sum()) / semanas
        filas[c] = {"unidades_semanales_antes": round(antes, 1), "unidades_semanales_despues": round(despues, 1),
                    "variacion_unidades_semanales": round(despues - antes, 1),
                    "variacion_porcentual": round((despues / antes - 1) * 100, 1)}
    _, historico = _estado()
    nuevo = escenario[variable]
    fuera = bool((nuevo.max() > historico[variable].max()) or (nuevo.min() < historico[variable].min()))
    total_antes, total_despues = base["prediccion"].sum() / semanas, escenario["prediccion"].sum() / semanas
    return {
        "escenario": {"variable": variable, "cambio": cambio, "tipo": tipo,
                      "categoria": categoria or "todas", "region": region or "todas"},
        "base": f"condiciones de las últimas {semanas} semanas del histórico",
        "por_categoria": filas,
        "total_unidades_semanales": {"antes": round(float(total_antes), 1), "despues": round(float(total_despues), 1),
                                     "variacion_porcentual": round(float((total_despues / total_antes - 1) * 100), 1)},
        "valores_fuera_del_rango_historico": fuera,
        "nota": "Estimación del modelo sobre asociaciones del histórico, no una promesa causal. "
                + ("El escenario sale del rango histórico de la variable: la extrapolación es menos confiable."
                   if fuera else ""),
    }


@tool
def pronosticar_ventas_proxima_semana(region: Region, categoria: Categoria | None = None) -> dict:
    """Unidades que se esperan vender la semana que viene en una región, a partir del
    pronóstico del clima de esa semana (obtenido del server MCP de clima) y el último precio
    del cobre observado. Con categoria devuelve esa categoría; sin ella, todas. Úsala para
    '¿cuánto esperamos vender la semana que viene?'."""
    pronostico = clima.pronostico_semanal(region)
    if "error" in pronostico:
        return pronostico
    _, df = _estado()
    ultimo = df[df["semana"] == df["semana"].max()]
    cobre = float(ultimo["precio_cobre_usd_ton"].iloc[0])
    categorias = [categoria] if categoria else sorted(df["categoria"].unique())
    entrada = pd.DataFrame([{"categoria": c, "region": region,
                             "temperatura_media_c": pronostico["temperatura_media_c"],
                             "lluvia_mm": pronostico["lluvia_mm"], "precio_cobre_usd_ton": cobre}
                            for c in categorias])
    predicho = _predecir(entrada)
    return {
        "region": region, "semana": f"{pronostico['desde']} a {pronostico['hasta']}",
        "unidades_esperadas": {c: round(float(p), 1) for c, p in zip(categorias, predicho)},
        "total_unidades": round(float(predicho.sum()), 1),
        "clima_usado": {"temperatura_media_c": pronostico["temperatura_media_c"],
                        "lluvia_mm": pronostico["lluvia_mm"], "fuente": pronostico["fuente"]},
        "supuestos": f"Precio del cobre: último observado ({cobre:.0f} USD/ton, semana del "
                     f"{ultimo['semana'].iloc[0].date()}); no existe pronóstico del cobre.",
    }
