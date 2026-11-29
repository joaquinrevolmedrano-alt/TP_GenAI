"""Tools del modelo de attrition de RRHH: predecir, interpretar y simular (E2-03)."""

import json
from functools import lru_cache
from typing import Literal

import joblib
import numpy as np
import pandas as pd
from langchain_core.tools import tool
from sklearn.inspection import permutation_importance

from entrenar_attrition import CARPETA_MODELOS, OBJETIVO, cargar_empleados

UMBRAL_RIESGO = 0.5
VariableNumerica = Literal[
    "antiguedad_anios", "sueldo_vs_mercado_pct", "meses_sin_aumento", "horas_extra_mes",
    "distancia_km", "ultima_evaluacion", "capacitaciones_ultimo_anio", "satisfaccion_clima",
]
Categoria = Literal["area", "centro", "nivel", "modalidad"]
# Ya están expresadas en puntos porcentuales y pueden ser negativas: un cambio relativo
# (por ejemplo +10 %) las movería en sentido contrario al esperado.
SOLO_ABSOLUTO = {"sueldo_vs_mercado_pct"}


@lru_cache(maxsize=1)
def _estado():
    """Modelo entrenado y empleados actuales. Se cargan una sola vez."""
    ruta = CARPETA_MODELOS / "attrition.joblib"
    if not ruta.exists():
        raise FileNotFoundError("Falta el modelo: ejecutar python etapa2/entrenar_attrition.py")
    guardado = joblib.load(ruta)
    df = cargar_empleados()
    columnas = guardado["numericas"] + guardado["categoricas"]
    return guardado, df, columnas


def _probabilidades(guardado, X: pd.DataFrame) -> np.ndarray:
    return guardado["pipeline"].predict_proba(X)[:, 1]


def _redondear(x, n=3):
    return round(float(x), n)


@tool
def predecir_renuncia(id_empleado: int) -> dict:
    """Probabilidad de que un empleado concreto renuncie en el próximo año, según el
    modelo de attrition. Indicá el id_empleado. Devuelve la probabilidad, si está en
    riesgo (probabilidad >= 0,5) y los factores que más la aumentan en ese empleado."""
    guardado, df, columnas = _estado()
    fila = df[df["id_empleado"] == id_empleado]
    if fila.empty:
        return {"error": f"No existe el empleado {id_empleado}."}
    X = fila[columnas]
    prob = float(_probabilidades(guardado, X)[0])
    # Factores: cuánto bajaría la probabilidad si cada variable tuviera el valor típico.
    factores = []
    for col in columnas:
        tipico = df[col].median() if col in guardado["numericas"] else df[col].mode()[0]
        alterado = X.copy()
        alterado[col] = tipico
        efecto = prob - float(_probabilidades(guardado, alterado)[0])
        factores.append((col, X[col].iloc[0], efecto))
    factores.sort(key=lambda f: f[2], reverse=True)
    return {
        "id_empleado": id_empleado,
        "probabilidad_renuncia": _redondear(prob),
        "en_riesgo": prob >= UMBRAL_RIESGO,
        "umbral_riesgo": UMBRAL_RIESGO,
        "factores_que_mas_aumentan_el_riesgo": [
            {"variable": c, "valor": v if isinstance(v, str) else _redondear(v, 2),
             "puntos_porcentuales_sobre_el_valor_tipico": _redondear(e * 100, 1)}
            for c, v, e in factores[:3] if e > 0
        ],
    }


@tool
def interpretar_modelo() -> dict:
    """Explica qué variables pesan más en la probabilidad de renuncia y en qué sentido.
    Para cada variable devuelve su importancia (caída del AUC al desordenarla) y su
    efecto: puntos porcentuales de probabilidad que cambian, en promedio, al subir la
    variable un desvío estándar (numéricas) o al asignar cada categoría a todos
    (categóricas). Úsala para '¿qué factores explican las renuncias?'."""
    guardado, df, columnas = _estado()
    X, y = df[columnas], (df[OBJETIVO] == "Si").astype(int)
    base = _probabilidades(guardado, X)
    importancia = permutation_importance(
        guardado["pipeline"], X, y, scoring="roc_auc", n_repeats=10, random_state=42)
    filas = []
    for i, col in enumerate(columnas):
        fila = {"variable": col, "importancia_auc": _redondear(importancia.importances_mean[i], 4)}
        if col in guardado["numericas"]:
            desvio = float(df[col].std())
            mas = X.copy()
            mas[col] = X[col] + desvio
            efecto = float(np.mean(_probabilidades(guardado, mas) - base)) * 100
            fila.update(tipo="numérica", desvio_estandar=_redondear(desvio, 2),
                        efecto_pp_por_desvio=_redondear(efecto, 1),
                        sentido="aumenta la renuncia" if efecto > 0 else "reduce la renuncia")
        else:
            por_categoria = {}
            for categoria in sorted(df[col].unique()):
                alterado = X.copy()
                alterado[col] = categoria
                por_categoria[categoria] = _redondear(
                    (float(np.mean(_probabilidades(guardado, alterado))) - float(base.mean())) * 100, 1)
            fila.update(tipo="categórica", efecto_pp_por_categoria=por_categoria)
        filas.append(fila)
    filas.sort(key=lambda f: f["importancia_auc"], reverse=True)
    informe = json.loads((CARPETA_MODELOS / "attrition_metricas.json").read_text(encoding="utf-8"))
    return {
        "modelo": guardado["tipo"],
        "roc_auc_validacion_cruzada": _redondear(informe["sin_sueldo_bruto"][guardado["tipo"]]["cv"]["roc_auc"]),
        "variables_ordenadas_por_importancia": filas,
        "nota": "Asociaciones aprendidas de los datos, no efectos causales garantizados.",
    }


def _aplicar_cambio(serie: pd.Series, cambio: float, tipo: str, tope: float | None, minimo: float, maximo: float):
    nuevo = serie * (1 + cambio / 100) if tipo == "porcentual" else serie + cambio
    if tope is not None:
        # El tope limita hasta dónde se mueve el valor, sin tocar a quien ya lo superó.
        if cambio > 0:
            nuevo = np.where(serie >= tope, serie, np.minimum(nuevo, tope))
        else:
            nuevo = np.where(serie <= tope, serie, np.maximum(nuevo, tope))
    return pd.Series(np.clip(nuevo, minimo, maximo), index=serie.index)


@tool
def simular_escenario(
    variable: VariableNumerica,
    cambio: float,
    tipo: Literal["absoluto", "porcentual"] = "absoluto",
    tope: float | None = None,
    umbral: float = UMBRAL_RIESGO,
    filtro_columna: Categoria | None = None,
    filtro_valor: str | None = None,
) -> dict:
    """Simula cambiar una variable de los empleados y compara el riesgo de renuncia
    antes y después. 'cambio' se suma (tipo 'absoluto', en las unidades de la variable)
    o se aplica como porcentaje (tipo 'porcentual', solo para variables que no están
    ya en puntos porcentuales; sueldo_vs_mercado_pct siempre es 'absoluto'). 'tope' limita hasta qué valor se
    mueve la variable: por ejemplo, acercar el sueldo 10 puntos al mercado es
    variable='sueldo_vs_mercado_pct', cambio=10, tope=0 (quien ya está en o sobre el
    mercado no cambia). 'umbral' define 'en riesgo' (probabilidad >= umbral). Con
    filtro_columna y filtro_valor se limita a un grupo, por ejemplo area='Operaciones'.
    Devuelve empleados afectados, en riesgo antes y después, cuántos dejan de estarlo
    y las renuncias esperadas (suma de probabilidades)."""
    if tipo == "porcentual" and variable in SOLO_ABSOLUTO:
        return {"error": f"{variable} está en puntos porcentuales y puede ser negativa: "
                         "usá tipo='absoluto' (por ejemplo cambio=10 son 10 puntos)."}
    guardado, df, columnas = _estado()
    if filtro_columna and filtro_valor is not None:
        grupo = df[df[filtro_columna] == filtro_valor]
        if grupo.empty:
            return {"error": f"No hay empleados con {filtro_columna} = {filtro_valor!r}.",
                    "valores_posibles": sorted(map(str, df[filtro_columna].unique()))}
    else:
        grupo = df
    X = grupo[columnas]
    antes = _probabilidades(guardado, X)
    escenario = X.copy()
    escenario[variable] = _aplicar_cambio(
        X[variable], cambio, tipo, tope, float(df[variable].min()), float(df[variable].max()))
    despues = _probabilidades(guardado, escenario)
    riesgo_antes, riesgo_despues = antes >= umbral, despues >= umbral
    return {
        "escenario": {"variable": variable, "cambio": cambio, "tipo": tipo, "tope": tope,
                      "grupo": f"{filtro_columna} = {filtro_valor}" if filtro_columna else "todos los empleados"},
        "empleados_en_el_grupo": int(len(grupo)),
        "empleados_con_la_variable_modificada": int((escenario[variable] != X[variable]).sum()),
        "umbral_riesgo": umbral,
        "en_riesgo_antes": int(riesgo_antes.sum()),
        "en_riesgo_despues": int(riesgo_despues.sum()),
        "dejan_de_estar_en_riesgo": int((riesgo_antes & ~riesgo_despues).sum()),
        "pasan_a_estar_en_riesgo": int((~riesgo_antes & riesgo_despues).sum()),
        "renuncias_esperadas_antes": _redondear(antes.sum(), 1),
        "renuncias_esperadas_despues": _redondear(despues.sum(), 1),
        "nota": "Estimación del modelo sobre asociaciones de los datos, no una promesa causal.",
    }
