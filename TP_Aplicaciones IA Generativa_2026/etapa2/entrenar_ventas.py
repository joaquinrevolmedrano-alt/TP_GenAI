"""Entrena y compara los modelos de ventas (E2-04). Uso, desde la carpeta del TP:

    python etapa2/entrenar_ventas.py

Regla de decisión, fijada antes de mirar resultados:
  1. Validación TEMPORAL, nunca aleatoria: mezclar semanas filtraría el futuro al pasado.
  2. Las últimas 40 semanas (el 20 %) quedan como prueba final. Con las 160 anteriores se
     compara con validación expansiva de 3 pliegues (entrena con las primeras 100, 120 y 140
     semanas y valida en las 20 siguientes).
  3. Gana el modelo con menor WAPE medio en esos 3 pliegues. Si dos quedan a menos de 2 %
     de diferencia relativa, se prefiere el más simple (orden: promedio, GLM, GLM cuadrático,
     LightGBM), porque se interpreta mejor y extrapola mejor ante cambios como el del cobre.
  4. La prueba final se informa para todos pero NO interviene en la elección.
  5. El elegido se reentrena con las 200 semanas y se guarda para inferencia.

WAPE = suma de errores absolutos / suma de unidades vendidas. Se usa en lugar del MAPE
porque algunas series tienen semanas con muy pocas unidades y el MAPE se dispara.
"""

import json
from pathlib import Path

import joblib
import numpy as np
from sklearn.metrics import mean_absolute_error, mean_squared_error, r2_score

from modelo_ventas import CANDIDATOS, OBJETIVO, VARIABLES, cargar_ventas

CARPETA_MODELOS = Path(__file__).resolve().parent / "modelos"
SEMANAS_PRUEBA = 40
PLIEGUES = [(100, 120), (120, 140), (140, 160)]  # (semanas de entrenamiento, hasta qué semana valida)
TOLERANCIA_RELATIVA = 0.02
ORDEN_SIMPLICIDAD = ["promedio", "glm_poisson", "glm_poisson_cuadratico", "lightgbm"]


def wape(y, p) -> float:
    return float(np.abs(y - p).sum() / np.abs(y).sum())


def metricas(y, p) -> dict:
    return {"wape": wape(y, p), "mae": float(mean_absolute_error(y, p)),
            "rmse": float(np.sqrt(mean_squared_error(y, p))), "r2": float(r2_score(y, p))}


def partir_por_semanas(df, hasta, desde=0):
    semanas = sorted(df["semana"].unique())
    return df[df["semana"].isin(semanas[desde:hasta])]


def evaluar(df) -> dict:
    semanas = sorted(df["semana"].unique())
    inicio_prueba = len(semanas) - SEMANAS_PRUEBA
    desarrollo = partir_por_semanas(df, inicio_prueba)
    prueba = partir_por_semanas(df, len(semanas), inicio_prueba)
    resultado = {}
    for nombre, fabrica in CANDIDATOS.items():
        wapes = []
        for entrenamiento, hasta in PLIEGUES:
            ent = partir_por_semanas(desarrollo, entrenamiento)
            val = partir_por_semanas(desarrollo, hasta, entrenamiento)
            modelo = fabrica().fit(ent[VARIABLES], ent[OBJETIVO])
            wapes.append(wape(val[OBJETIVO].to_numpy(), modelo.predict(val[VARIABLES])))
        modelo = fabrica().fit(desarrollo[VARIABLES], desarrollo[OBJETIVO])
        pred = modelo.predict(prueba[VARIABLES])
        por_categoria = {c: wape(g[OBJETIVO].to_numpy(), pred[prueba.index.get_indexer(g.index)])
                         for c, g in prueba.groupby("categoria")}
        resultado[nombre] = {"wape_pliegues": wapes, "wape_cv": float(np.mean(wapes)),
                             "prueba": metricas(prueba[OBJETIVO].to_numpy(), pred),
                             "wape_prueba_por_categoria": por_categoria}
    return resultado


def elegir(resultado: dict) -> str:
    mejor = min(resultado, key=lambda n: resultado[n]["wape_cv"])
    cercanos = [n for n in ORDEN_SIMPLICIDAD
                if resultado[n]["wape_cv"] <= resultado[mejor]["wape_cv"] * (1 + TOLERANCIA_RELATIVA)]
    return cercanos[0]


def mostrar(resultado: dict) -> None:
    for nombre, r in resultado.items():
        p = r["prueba"]
        print(f"{nombre:24s} CV WAPE {r['wape_cv']:.4f} {[round(w, 3) for w in r['wape_pliegues']]}  "
              f"| PRUEBA WAPE {p['wape']:.4f}  MAE {p['mae']:.1f}  RMSE {p['rmse']:.1f}  R2 {p['r2']:.3f}")


def entrenar() -> dict:
    df = cargar_ventas()
    resultado = evaluar(df)
    mostrar(resultado)
    elegido = elegir(resultado)
    print(f"\nModelo elegido: {elegido}")
    final = CANDIDATOS[elegido]().fit(df[VARIABLES], df[OBJETIVO])
    CARPETA_MODELOS.mkdir(exist_ok=True)
    joblib.dump({"pipeline": final, "tipo": elegido, "variables": VARIABLES}, CARPETA_MODELOS / "ventas.joblib")
    informe = {"elegido": elegido, "filas": int(len(df)), "semanas": int(df["semana"].nunique()),
               "semanas_prueba": SEMANAS_PRUEBA, "pliegues": PLIEGUES, "candidatos": resultado}
    (CARPETA_MODELOS / "ventas_metricas.json").write_text(
        json.dumps(informe, indent=2, ensure_ascii=False), encoding="utf-8")
    return informe


if __name__ == "__main__":
    entrenar()
