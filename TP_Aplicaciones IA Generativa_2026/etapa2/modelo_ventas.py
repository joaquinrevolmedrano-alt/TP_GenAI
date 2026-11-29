"""Modelos de ventas semanales de Supply chain: diseño de variables y candidatos (E2-04).

Las clases viven acá, y no en el script de entrenamiento, para que joblib pueda cargar
el modelo guardado desde cualquier módulo.
"""

from pathlib import Path

import lightgbm as lgb
import numpy as np
import pandas as pd
from sklearn.base import BaseEstimator, RegressorMixin, TransformerMixin
from sklearn.compose import ColumnTransformer
from sklearn.linear_model import PoissonRegressor
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import OneHotEncoder

CSV_VENTAS = Path(__file__).resolve().parents[1] / "datos" / "etapa2" / "ventas.csv"
OBJETIVO = "unidades_vendidas"
CLIMA = ["temperatura_media_c", "lluvia_mm", "precio_cobre_usd_ton"]
CATEGORICAS = ["categoria", "region"]
VARIABLES = CATEGORICAS + CLIMA
SEMILLA = 42


def cargar_ventas() -> pd.DataFrame:
    """Lee el histórico de ventas del archivo de datos de la Etapa 2, ordenado por semana."""
    df = pd.read_csv(CSV_VENTAS, encoding="utf-8", parse_dates=["semana"])
    return df.sort_values(["semana", "region", "categoria"]).reset_index(drop=True)


class DisenioPorCategoria(BaseEstimator, TransformerMixin):
    """Una serie por categoría y región, y una pendiente propia por categoría.

    Las ventas de cada categoría reaccionan distinto al clima y al cobre (Aires sube con el
    calor y Calefacción baja, por ejemplo): un coeficiente global mezclaría esos efectos.
    Las variables se estandarizan con los valores del entrenamiento.
    """

    def __init__(self, cuadratica: bool = False):
        self.cuadratica = cuadratica

    def fit(self, X, y=None):
        self.media_ = X[CLIMA].mean()
        self.desvio_ = X[CLIMA].std()
        self.categorias_ = sorted(X["categoria"].unique())
        self.series_ = sorted((X["categoria"] + "|" + X["region"]).unique())
        return self

    def transform(self, X):
        z = (X[CLIMA] - self.media_) / self.desvio_
        categoria = X["categoria"].to_numpy()
        columnas = {}
        serie = (X["categoria"] + "|" + X["region"]).to_numpy()
        for nombre in self.series_:
            columnas[f"serie={nombre}"] = (serie == nombre).astype(float)
        for c in self.categorias_:
            es = (categoria == c).astype(float)
            for variable in CLIMA:
                columnas[f"{c}:{variable}"] = es * z[variable].to_numpy()
            if self.cuadratica:
                columnas[f"{c}:temperatura^2"] = es * z["temperatura_media_c"].to_numpy() ** 2
        return pd.DataFrame(columnas, index=X.index)


def modelo_glm(cuadratica: bool = False) -> Pipeline:
    """Regresión de Poisson (log de las unidades es lineal): efectos multiplicativos."""
    return Pipeline([
        ("disenio", DisenioPorCategoria(cuadratica=cuadratica)),
        ("modelo", PoissonRegressor(alpha=1e-4, max_iter=2000)),
    ])


def modelo_lightgbm() -> Pipeline:
    prep = ColumnTransformer([
        ("num", "passthrough", CLIMA),
        ("cat", OneHotEncoder(handle_unknown="ignore"), CATEGORICAS),
    ])
    modelo = lgb.LGBMRegressor(
        objective="poisson", n_estimators=400, learning_rate=0.05, num_leaves=15,
        min_child_samples=20, subsample=0.8, subsample_freq=1, colsample_bytree=0.8,
        random_state=SEMILLA, verbose=-1,
    )
    return Pipeline([("prep", prep), ("modelo", modelo)])


class PromedioHistorico(BaseEstimator, RegressorMixin):
    """Referencia: promedio histórico de cada categoría y región, ignora el clima."""

    def fit(self, X, y):
        clave = X["categoria"] + "|" + X["region"]
        self.medias_ = pd.Series(np.asarray(y), index=clave.to_numpy()).groupby(level=0).mean()
        self.global_ = float(np.mean(y))
        return self

    def predict(self, X):
        clave = X["categoria"] + "|" + X["region"]
        return clave.map(self.medias_).fillna(self.global_).to_numpy()


CANDIDATOS = {
    "promedio": PromedioHistorico,
    "glm_poisson": lambda: modelo_glm(False),
    "glm_poisson_cuadratico": lambda: modelo_glm(True),
    "lightgbm": modelo_lightgbm,
}
