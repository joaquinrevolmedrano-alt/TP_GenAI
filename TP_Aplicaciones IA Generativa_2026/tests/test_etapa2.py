"""Ejecuta los casos de Etapa 2 en un proceso aparte (ver casos_etapa2.py)."""
import subprocess
import sys
import unittest
from pathlib import Path

CASOS = Path(__file__).resolve().parent / "casos_etapa2.py"


class Etapa2Test(unittest.TestCase):
    def test_orquestador_adaptador_y_app(self):
        proceso = subprocess.run([sys.executable, str(CASOS)], capture_output=True, text=True,
                                 encoding="utf-8", timeout=180)
        self.assertEqual(proceso.returncode, 0, proceso.stderr[-3000:])


if __name__ == "__main__":
    unittest.main()
