"""Índice local del manual de políticas de RRHH de Hornero (E2-02)."""

import hashlib
import json
import os
import re
import tempfile
from pathlib import Path

# PyTorch y FAISS comparten OpenMP en macOS.
os.environ.setdefault("OMP_NUM_THREADS", "1")

import faiss
import pdfplumber
from sentence_transformers import SentenceTransformer

BASE = Path(__file__).resolve().parent
MANUAL = BASE.parent / "datos" / "etapa2" / "manual_politicas_rrhh.pdf"
MODELO = "sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2"
PIE_DE_PAGINA = re.compile(r"(?m)^Hornero: Manual de políticas de Recursos Humanos\. Uso interno\. Página \d+\n?")


def _leer_manual() -> tuple[str, list[tuple[str, list[str]]]]:
    """Devuelve el texto fuera de las tablas y las tablas como (encabezados, filas)."""
    texto, tablas = [], []
    with pdfplumber.open(MANUAL) as pdf:
        for pagina in pdf.pages:
            cajas = [t.bbox for t in pagina.find_tables()]

            def fuera_de_tabla(obj):
                return all(not (x0 <= obj["x0"] < x1 and top <= obj["top"] < bottom)
                           for x0, top, x1, bottom in cajas)

            texto.append(pagina.filter(fuera_de_tabla).extract_text() or "")
            for tabla in pagina.find_tables():
                encabezados, *filas = tabla.extract()
                tablas.append((encabezados, filas))
    return PIE_DE_PAGINA.sub("", "\n".join(texto)), tablas


def _limpiar(texto: str) -> str:
    return " ".join(texto.split())


def extraer_chunks() -> list[str]:
    """Un fragmento por subsección, por viñeta de beneficios y por fila de la tabla de licencias."""
    texto, tablas = _leer_manual()
    partes = re.split(r"(?m)^(\d+)\. ([^\n]+)\n", texto)
    chunks = []
    intro = _limpiar(partes[0].split("\n", 2)[-1])  # sin el título del documento
    if intro:
        chunks.append(f"Alcance del manual — {intro}")
    for titulo, cuerpo in zip(partes[2::3], partes[3::3]):
        if titulo.startswith("Licencias"):
            # El encabezado de la tabla quedó fuera del texto: solo queda la nota final.
            for encabezados, filas in tablas:
                for fila in filas:
                    campos = " | ".join(f"{h}: {_limpiar(v)}" for h, v in zip(encabezados, fila))
                    chunks.append(f"{titulo} — {campos}")
            chunks.append(f"{titulo} — {_limpiar(cuerpo)}")
        elif titulo.startswith("Beneficios"):
            chunks.extend(f"{titulo} — {_limpiar(b)}" for b in cuerpo.split("•")[1:])
        else:
            subsecciones = re.split(r"(?m)^(\d+\.\d+ [^\n]+)\n", cuerpo)
            if len(subsecciones) > 1:
                for sub, texto_sub in zip(subsecciones[1::2], subsecciones[2::2]):
                    chunks.append(f"{titulo} — {sub}: {_limpiar(texto_sub)}")
            else:
                chunks.append(f"{titulo} — {_limpiar(cuerpo)}")
    return [c for c in chunks if not c.endswith("— ")]


def abrir_indice(modelo: SentenceTransformer):
    """Carga el índice guardado o lo construye una vez. La firma incluye PDF, modelo y código."""
    firma = hashlib.sha256(
        MANUAL.read_bytes() + MODELO.encode() + Path(__file__).read_bytes()
    ).hexdigest()[:16]
    raiz = BASE / "indices"
    destino = raiz / firma
    if not destino.exists():
        raiz.mkdir(exist_ok=True)
        chunks = extraer_chunks()
        vectores = modelo.encode(chunks, normalize_embeddings=True)
        indice = faiss.IndexFlatIP(vectores.shape[1])
        indice.add(vectores)
        with tempfile.TemporaryDirectory(dir=raiz) as tmp:
            carpeta = Path(tmp) / "politicas"
            carpeta.mkdir()
            faiss.write_index(indice, str(carpeta / "politicas.faiss"))
            (carpeta / "chunks.json").write_text(
                json.dumps(chunks, ensure_ascii=False, indent=2), encoding="utf-8")
            try:
                carpeta.rename(destino)
            except OSError:
                if not destino.is_dir():
                    raise
    return faiss.read_index(str(destino / "politicas.faiss")), json.loads(
        (destino / "chunks.json").read_text(encoding="utf-8"))


if __name__ == "__main__":
    import sys

    modelo = SentenceTransformer(MODELO, device="cpu")
    indice, chunks = abrir_indice(modelo)
    consulta = " ".join(sys.argv[1:]) or "¿Cuántos días por semana puedo trabajar remoto?"
    _, ids = indice.search(modelo.encode([consulta], normalize_embeddings=True), 4)
    print(len(chunks), "fragmentos")
    for puesto, i in enumerate(ids[0], 1):
        print(puesto, chunks[i][:160])
