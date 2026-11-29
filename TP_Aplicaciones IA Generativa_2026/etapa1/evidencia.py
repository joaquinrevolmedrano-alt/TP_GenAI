"""Catálogo de fuentes y comprobaciones mecánicas de las citas del revisor."""
import hashlib
import unicodedata


def normalizar_cita(texto: str) -> str:
    """Tolera espacios, Unicode equivalente y un par de comillas externas."""
    texto = unicodedata.normalize("NFC", texto).strip()
    if len(texto) >= 2 and (texto[0], texto[-1]) in {
            ('"', '"'), ("'", "'"), ("“", "”"), ("«", "»")}:
        texto = texto[1:-1]
    return " ".join(texto.split())


def catalogar_fuentes(brief: dict) -> dict[str, dict]:
    """Incluye fuentes autorizadas para datos; historial sirve solo para variar el enfoque."""
    fuentes = {}

    def agregar(tipo, texto, referencia):
        firma = hashlib.sha256(texto.encode("utf-8")).hexdigest()
        fuentes[f"{tipo}:{firma}"] = {"tipo": tipo, "texto": texto, "referencia": referencia}

    agregar("pedido", brief["pedido"], "Pedido original")
    for grupo, textos in brief["reglas_aplicables"].items():
        for texto in textos:
            agregar("guia", texto, grupo)
    for texto in brief.get("legales_revision", []):
        agregar("guia", texto, "Legal aplicable")
    return fuentes


def comprobar_citas(comprobaciones: list[dict], fuentes: dict[str, dict]) -> list[str]:
    """Verifica existencia y atribución literal; no decide respaldo semántico ni cobertura."""
    errores = []
    for item in comprobaciones:
        dato = item["dato"]
        resultado = item["resultado"]
        if resultado == "sin_respaldo":
            errores.append(f"{dato}: el revisor declara falta de respaldo; quitarlo o usar un marcador.")
            continue
        if resultado == "marcador":
            continue
        fuente = fuentes.get(item["fuente_id"])
        if fuente is None:
            errores.append(f"{dato}: fuente inexistente; revisar la atribución contra el catálogo.")
            continue
        cita = normalizar_cita(item["evidencia"])
        if not cita or cita not in normalizar_cita(fuente["texto"]):
            errores.append(f"{dato}: la cita no aparece en la fuente indicada; contrastar con el original. "
                           "Si el dato carece de respaldo, quitarlo o usar un marcador.")
    return errores


def comprobar_contacto(requerido: bool, frase: str | None, texto: str) -> list[str]:
    """Comprueba presencia literal; la interpretación de la vía de contacto es del revisor."""
    if not requerido:
        return []
    if not frase or not normalizar_cita(frase):
        return ["La guía exige contacto directo para esta pieza; incluir una vía de contacto. "
                "En email alcanza con invitar a responder este correo."]
    if normalizar_cita(frase) not in normalizar_cita(texto):
        return ["La frase de contacto declarada no aparece en la pieza; incluirla en el texto o citar la presente."]
    return []
