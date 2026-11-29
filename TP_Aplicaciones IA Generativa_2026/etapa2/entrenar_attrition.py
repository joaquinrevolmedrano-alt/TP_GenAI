"""Entrena y compara los modelos de attrition (E2-03). Uso, desde la carpeta del TP:

    python etapa2/entrenar_attrition.py

Regla de decisión, fijada antes de mirar resultados:
  1. Se separa el 20 % de los empleados (estratificado, semilla 42) como prueba final.
  2. Con el 80 % restante se compara cada modelo por validación cruzada estratificada de 5
     pliegues. Gana el de mayor ROC AUC medio; si la diferencia es menor a 0,005 se elige
     la regresión logística por ser más fácil de interpretar.
  3. La elección NO usa el conjunto de prueba: ese se informa al final para ambos modelos.
  4. El modelo elegido se reentrena con todos los empleados y se guarda para inferencia.
"""

import json
from pathlib import Path

import joblib
import lightgbm as lgb
import numpy as np
import pandas as pd
from sklearn.compose import ColumnTransformer
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import average_precision_score, brier_score_loss, log_loss, roc_auc_score
from sklearn.model_selection import StratifiedKFold, cross_validate, train_test_split
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import OneHotEncoder, StandardScaler

from db import crear_engine

CARPETA_MODELOS = Path(__file__).resolve().parent / "modelos"
SEMILLA = 42
OBJETIVO = "renuncio"
CATEGORICAS = ["area", "centro", "nivel", "modalidad"]
NUMERICAS = [
    "antiguedad_anios", "sueldo_vs_mercado_pct", "meses_sin_aumento", "horas_extra_mes",
    "distancia_km", "ultima_evaluacion", "capacitaciones_ultimo_anio", "satisfaccion_clima",
]
# sueldo_bruto se excluye por defecto: ver la bitácora (se compara con y sin esa variable).
MEDIDAS = {"roc_auc": "roc_auc", "pr_auc": "average_precision",
           "log_loss": "neg_log_loss", "brier": "neg_brier_score"}


def cargar_empleados() -> pd.DataFrame:
    """Lee la tabla `empleados` de la base SQLite de RRHH (se arma sola desde empleados.csv)."""
    return pd.read_sql("select * from empleados order by id_empleado", crear_engine("rrhh"))


def modelo_logistico(numericas, categoricas):
    prep = ColumnTransformer([
        ("num", StandardScaler(), numericas),
        ("cat", OneHotEncoder(handle_unknown="ignore"), categoricas),
    ])
    return Pipeline([("prep", prep), ("modelo", LogisticRegression(C=1.0, max_iter=2000))])


def modelo_lightgbm(numericas, categoricas):
    prep = ColumnTransformer([
        ("num", "passthrough", numericas),
        ("cat", OneHotEncoder(handle_unknown="ignore"), categoricas),
    ])
    # Parámetros conservadores: 2.000 filas no justifican árboles grandes.
    modelo = lgb.LGBMClassifier(
        n_estimators=250, learning_rate=0.03, num_leaves=8, min_child_samples=30,
        subsample=0.8, subsample_freq=1, colsample_bytree=0.8, reg_lambda=1.0,
        random_state=SEMILLA, verbose=-1,
    )
    return Pipeline([("prep", prep), ("modelo", modelo)])


def metricas_prueba(pipeline, X, y) -> dict:
    p = pipeline.predict_proba(X)[:, 1]
    return {"roc_auc": roc_auc_score(y, p), "pr_auc": average_precision_score(y, p),
            "log_loss": log_loss(y, p), "brier": brier_score_loss(y, p)}


def comparar(df: pd.DataFrame, numericas: list[str]) -> dict:
    X, y = df[numericas + CATEGORICAS], (df[OBJETIVO] == "Si").astype(int)
    X_ent, X_pru, y_ent, y_pru = train_test_split(X, y, test_size=0.2, stratify=y, random_state=SEMILLA)
    cv = StratifiedKFold(5, shuffle=True, random_state=SEMILLA)
    resultado = {}
    for nombre, fabrica in (("logistica", modelo_logistico), ("lightgbm", modelo_lightgbm)):
        modelo = fabrica(numericas, CATEGORICAS)
        cruzado = cross_validate(modelo, X_ent, y_ent, cv=cv, scoring=MEDIDAS)
        cv_medias = {k: float(np.mean(cruzado[f"test_{k}"]) * (-1 if k in ("log_loss", "brier") else 1))
                     for k in MEDIDAS}
        cv_desvio_auc = float(np.std(cruzado["test_roc_auc"]))
        modelo.fit(X_ent, y_ent)
        resultado[nombre] = {"cv": cv_medias, "cv_desvio_roc_auc": cv_desvio_auc,
                             "prueba": metricas_prueba(modelo, X_pru, y_pru)}
    return resultado


def elegir(resultado: dict) -> str:
    auc_log = resultado["logistica"]["cv"]["roc_auc"]
    auc_lgb = resultado["lightgbm"]["cv"]["roc_auc"]
    return "lightgbm" if auc_lgb - auc_log >= 0.005 else "logistica"


def mostrar(titulo: str, resultado: dict) -> None:
    print(f"\n== {titulo}")
    for nombre, r in resultado.items():
        cv, pr = r["cv"], r["prueba"]
        print(f"{nombre:10s} CV  AUC {cv['roc_auc']:.4f} (±{r['cv_desvio_roc_auc']:.4f})  "
              f"PR-AUC {cv['pr_auc']:.4f}  logloss {cv['log_loss']:.4f}  brier {cv['brier']:.4f}")
        print(f"{'':10s} PRU AUC {pr['roc_auc']:.4f}  PR-AUC {pr['pr_auc']:.4f}  "
              f"logloss {pr['log_loss']:.4f}  brier {pr['brier']:.4f}")


def entrenar() -> dict:
    df = cargar_empleados()
    base = comparar(df, NUMERICAS)
    con_bruto = comparar(df, NUMERICAS + ["sueldo_bruto"])
    mostrar("Variables elegidas (sin sueldo_bruto)", base)
    mostrar("Con sueldo_bruto (comparación)", con_bruto)

    elegido = elegir(base)
    print(f"\nModelo elegido: {elegido}")
    fabrica = modelo_logistico if elegido == "logistica" else modelo_lightgbm
    final = fabrica(NUMERICAS, CATEGORICAS)
    final.fit(df[NUMERICAS + CATEGORICAS], (df[OBJETIVO] == "Si").astype(int))

    CARPETA_MODELOS.mkdir(exist_ok=True)
    joblib.dump({"pipeline": final, "numericas": NUMERICAS, "categoricas": CATEGORICAS,
                 "tipo": elegido}, CARPETA_MODELOS / "attrition.joblib")
    informe = {"elegido": elegido, "variables_numericas": NUMERICAS, "variables_categoricas": CATEGORICAS,
               "sin_sueldo_bruto": base, "con_sueldo_bruto": con_bruto,
               "filas": int(len(df)), "tasa_renuncia": float((df[OBJETIVO] == "Si").mean())}
    (CARPETA_MODELOS / "attrition_metricas.json").write_text(
        json.dumps(informe, indent=2, ensure_ascii=False), encoding="utf-8")
    return informe


if __name__ == "__main__":
    entrenar()
