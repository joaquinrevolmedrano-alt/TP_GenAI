"""
main.py: aplicación de Streamlit de la Etapa 2 (Marketing, RRHH y Supply chain).

Cómo correrla (desde esta carpeta, con el venv activado):
    streamlit run main.py
"""

import streamlit as st

from agentes import responder

st.set_page_config(page_title="Hornero", page_icon="🏠")
st.title("🏠 Hornero")
st.caption("Un único asistente: el orquestador delega en Marketing, Recursos Humanos y Supply chain")

if "historial" not in st.session_state:
    st.session_state.historial = []


def mostrar_detalle(detalle: list[dict]):
    if not detalle:
        return
    with st.expander("Ver detalle (agentes, tools y tiempos)"):
        for paso in detalle:
            st.markdown(f"**{paso['titulo']}**")
            st.text(paso["contenido"])


for mensaje in st.session_state.historial:
    with st.chat_message(mensaje["rol"]):
        st.markdown(mensaje["contenido"])
        mostrar_detalle(mensaje.get("detalle", []))

if pregunta := st.chat_input("Escribí tu consulta..."):
    st.session_state.historial.append({"rol": "user", "contenido": pregunta})
    with st.chat_message("user"):
        st.markdown(pregunta)

    with st.chat_message("assistant"):
        with st.spinner("Pensando..."):
            resultado = responder(pregunta)
        st.markdown(resultado["respuesta"])
        mostrar_detalle(resultado.get("detalle", []))

    st.session_state.historial.append({
        "rol": "assistant",
        "contenido": resultado["respuesta"],
        "detalle": resultado.get("detalle", []),
    })
