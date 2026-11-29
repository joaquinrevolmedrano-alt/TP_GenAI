"""Bases SQLite de la Etapa 2: una por área, construidas desde los CSV y abiertas en solo lectura.

Cada área tiene su propio archivo (`rrhh.db` con `empleados` y `supply.db` con `ventas`): un
agente SQL conectado a una base no puede ver las tablas de la otra, porque no están en su
archivo. Las bases se generan solas desde `datos/etapa2/*.csv` la primera vez que se usan y
se vuelven a generar si el CSV es más nuevo. Solo la construcción escribe; los agentes abren
el archivo con `mode=ro`, de modo que SQLite rechaza cualquier escritura.
"""

import os
import sqlite3
from pathlib import Path

import pandas as pd
from sqlalchemy import create_engine
from sqlalchemy.engine import Engine

RAIZ_TP = Path(__file__).resolve().parents[1]
DATOS = RAIZ_TP / "datos" / "etapa2"
CARPETA_BASES = Path(__file__).resolve().parent / "bases"

# área: (archivo de la base, tabla, CSV, columnas únicas, columnas de fecha)
AREAS = {
    "rrhh": ("rrhh.db", "empleados", "empleados.csv", ["id_empleado"], []),
    "supply": ("supply.db", "ventas", "ventas.csv", ["semana", "region", "categoria"], ["semana"]),
}


def ruta_base(area: str) -> Path:
    return CARPETA_BASES / AREAS[area][0]


def crear_base(area: str, forzar: bool = False) -> Path:
    """Construye la base del área desde su CSV si falta o está desactualizada.

    SQLite no tiene tipo fecha: `semana` se guarda como texto ISO (AAAA-MM-DD), que ordena y
    se filtra bien con strftime. Se arma en un archivo temporal y se reemplaza de una vez.
    """
    _, tabla, csv, unicas, fechas = AREAS[area]
    destino, origen = ruta_base(area), DATOS / csv
    if destino.exists() and not forzar and destino.stat().st_mtime >= origen.stat().st_mtime:
        return destino
    df = pd.read_csv(origen, encoding="utf-8")
    for columna in fechas:
        df[columna] = pd.to_datetime(df[columna]).dt.strftime("%Y-%m-%d")
    CARPETA_BASES.mkdir(exist_ok=True)
    temporal = destino.with_suffix(".db.tmp")
    temporal.unlink(missing_ok=True)
    conexion = sqlite3.connect(temporal)
    try:
        df.to_sql(tabla, conexion, index=False)
        columnas = ", ".join(f'"{c}"' for c in unicas)
        conexion.execute(f'CREATE UNIQUE INDEX "ux_{tabla}" ON "{tabla}" ({columnas})')
        conexion.commit()
    finally:
        conexion.close()
    os.replace(temporal, destino)
    return destino


def crear_engine(area: str) -> Engine:
    """Engine de SQLAlchemy sobre la base del área, abierta SOLO en lectura.

    La conexión usa `mode=ro` de SQLite: INSERT, UPDATE, DELETE y DDL fallan con
    «attempt to write a readonly database». La ruta se pasa como URI con `as_uri()`, que
    codifica los espacios y funciona igual en Windows y macOS.
    """
    uri = crear_base(area).as_uri() + "?mode=ro"
    return create_engine("sqlite://", creator=lambda: sqlite3.connect(uri, uri=True, check_same_thread=False))
