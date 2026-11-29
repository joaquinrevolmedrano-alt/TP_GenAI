"""Adaptador que reutiliza el flujo de Marketing de la Etapa 1 como un área más.

Etapa 1 importa `tools`, `validaciones` y `rag_guia` con esos nombres a secas, y a veces lo
hace dentro de una función, en el momento de usarse. Etapa 2 tiene su propio `tools.py` y su
propio `agentes.py`. Para reutilizar Marketing sin copiar código ni pisar módulos:

- Los nombres de módulo se calculan listando las carpetas, no con una lista fija: un módulo
  nuevo de Etapa 1 queda cubierto sin tocar este archivo.
- Los módulos de Etapa 1 cuyo nombre NO existe en Etapa 2 (por ejemplo `rag_guia`) se cargan
  al inicio y quedan disponibles para los imports tardíos.
- Los que SÍ chocan (por ejemplo `tools` y `agentes`) se cargan aparte y se intercambian
  solo mientras corre Marketing; al terminar se restauran los de Etapa 2. Un candado evita
  que dos consultas simultáneas mezclen los intercambios.
"""

import importlib
import importlib.util
import sys
import threading
from contextlib import contextmanager
from functools import lru_cache
from pathlib import Path

ETAPA1 = Path(__file__).resolve().parents[1] / "etapa1"
ETAPA2 = Path(__file__).resolve().parent
_CANDADO = threading.RLock()
_DE_ETAPA1: dict = {}  # copias de Etapa 1 de los módulos que chocan con los de Etapa 2


def _nombres(carpeta: Path) -> set[str]:
    return {archivo.stem for archivo in carpeta.glob("*.py") if archivo.stem != "main"}


def _chocan() -> set[str]:
    return _nombres(ETAPA1) & _nombres(ETAPA2)


@contextmanager
def _modulos_de_etapa1():
    """Mientras dura el bloque, `tools`, `agentes`, etc. son los de Etapa 1 y su carpeta está en la ruta."""
    with _CANDADO:
        propios = {n: sys.modules.pop(n) for n in _chocan() if n in sys.modules}
        sys.modules.update(_DE_ETAPA1)
        sys.path.insert(0, str(ETAPA1))
        try:
            yield
        finally:
            sys.path.remove(str(ETAPA1))
            for nombre in _chocan():
                sys.modules.pop(nombre, None)
            sys.modules.update(propios)


@lru_cache(maxsize=1)
def _cargar_etapa1():
    with _CANDADO:
        propios = {n: sys.modules.pop(n) for n in _chocan() if n in sys.modules}
        sys.path.insert(0, str(ETAPA1))
        try:
            spec = importlib.util.spec_from_file_location("marketing_etapa1", ETAPA1 / "agentes.py")
            modulo = importlib.util.module_from_spec(spec)
            sys.modules["marketing_etapa1"] = modulo
            spec.loader.exec_module(modulo)
            for nombre in _nombres(ETAPA1) - _chocan():  # sin colisión: quedan cargados y disponibles
                importlib.import_module(nombre)
        finally:
            sys.path.remove(str(ETAPA1))
            for nombre in _chocan():
                if nombre in sys.modules:
                    _DE_ETAPA1[nombre] = sys.modules.pop(nombre)
            sys.modules.update(propios)
    return modulo


def consultar_marketing(pregunta: str) -> dict:
    """Ejecuta el flujo de Marketing de Etapa 1 sin modificarlo. Devuelve {"respuesta", "detalle"}."""
    modulo = _cargar_etapa1()
    with _modulos_de_etapa1():
        return modulo.responder(pregunta)
