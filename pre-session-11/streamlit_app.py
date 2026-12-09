from os import getenv

import httpx
import streamlit as st

from app.schemas import DetailLevel, OutputFormat, ProjectType

PROJECT_LABELS = {
    ProjectType.MOBILE_APP: "Aplicación móvil",
    ProjectType.WEB_SAAS: "SaaS web",
    ProjectType.INTERNAL_TOOL: "Herramienta interna",
    ProjectType.DATA_PIPELINE: "Canal de datos",
}
DETAIL_LABELS = {
    DetailLevel.SUMMARY: "Resumen",
    DetailLevel.MEDIUM: "Intermedio",
    DetailLevel.DETAILED: "Detallado",
}
FORMAT_LABELS = {
    OutputFormat.PHASES_TABLE: "Tabla por fases",
    OutputFormat.LINE_ITEMS: "Lista de tareas",
    OutputFormat.NARRATIVE: "Narrativo",
}


def post(path: str, **kwargs) -> dict | None:
    api_url = getenv("ESTIMATOR_API_URL", "http://127.0.0.1:8766").rstrip("/")
    try:
        response = httpx.post(f"{api_url}{path}", timeout=150, **kwargs)
        response.raise_for_status()
    except httpx.RequestError:
        st.error("No se pudo conectar con FastAPI. Comprueba que el servidor esté iniciado.")
        return None
    except httpx.HTTPStatusError as exc:
        try:
            detail = exc.response.json().get("detail")
        except ValueError:
            detail = None
        st.error(detail if isinstance(detail, str) else "El servicio devolvió un error.")
        return None
    return response.json()


def new_conversation() -> None:
    created = post("/sessions")
    if created is None:
        st.stop()
    st.session_state.session_id = created["session_id"]
    st.session_state.turns = []
    st.session_state.metadata = {}


def main() -> None:
    st.set_page_config(page_title="Estimador de software")
    st.title("Estimador de software")

    if st.sidebar.button("Nueva conversación") or "session_id" not in st.session_state:
        new_conversation()
    session_id = st.session_state.session_id

    with st.form("estimate"):
        transcript = st.text_area("Transcripción o cambio de alcance", max_chars=20_000, height=160)
        files = st.file_uploader(
            "Adjuntos (PDF o Word)", type=["pdf", "docx"], accept_multiple_files=True, key=f"files-{session_id}"
        )
        project_type = st.selectbox(
            "Tipo de proyecto", list(PROJECT_LABELS), index=1, format_func=PROJECT_LABELS.__getitem__
        )
        detail = st.selectbox("Nivel de detalle", list(DETAIL_LABELS), index=1, format_func=DETAIL_LABELS.__getitem__)
        output = st.selectbox("Formato de salida", list(FORMAT_LABELS), format_func=FORMAT_LABELS.__getitem__)
        submitted = st.form_submit_button("Enviar", type="primary")

    if submitted and not transcript.strip():
        st.error("Escribe la transcripción o el cambio de alcance.")
    elif submitted:
        with st.spinner("Generando estimación…"):
            result = post(
                f"/sessions/{session_id}/estimate",
                data={
                    "transcript": transcript,
                    "project_type": project_type,
                    "detail_level": detail,
                    "output_format": output,
                },
                files=[("attachments", (f.name, f.getvalue())) for f in files] or None,
            )
        if result is not None:
            st.session_state.turns.append((transcript, [f.name for f in files], result["text"]))
            st.session_state.metadata = result["project_metadata"]
            if not result["metadata_updated"]:
                st.warning("La memoria del proyecto no se pudo actualizar en este turno.")

    # El más reciente primero, para verlo sin desplazarse.
    for user, names, answer in reversed(st.session_state.turns):
        with st.chat_message("user"):
            st.text(user)
            if names:
                st.caption("Adjuntos: " + ", ".join(names))
        with st.chat_message("assistant"):
            st.markdown(answer)

    st.sidebar.subheader("project_metadata")
    st.sidebar.json(st.session_state.metadata)


if __name__ == "__main__":
    main()
