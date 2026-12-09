from os import getenv

import httpx
import streamlit as st
from pydantic import ValidationError

from app.schemas import DetailLevel, EstimationRequest, EstimationResponse, OutputFormat, ProjectType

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


def main() -> None:
    st.set_page_config(page_title="Estimador de software")
    st.title("Estimador de software")
    st.caption("Describe el proyecto y elige cómo quieres recibir la estimación.")

    with st.form("estimate"):
        description = st.text_area("Descripción del proyecto", max_chars=2000, height=180)
        project_type = st.selectbox("Tipo de proyecto", list(PROJECT_LABELS), format_func=PROJECT_LABELS.__getitem__)
        detail = st.selectbox("Nivel de detalle", list(DETAIL_LABELS), index=1, format_func=DETAIL_LABELS.__getitem__)
        output = st.selectbox("Formato de salida", list(FORMAT_LABELS), format_func=FORMAT_LABELS.__getitem__)
        submitted = st.form_submit_button("Generar estimación", type="primary")

    if not submitted:
        return

    try:
        payload = EstimationRequest(
            description=description, project_type=project_type, detail_level=detail, output_format=output
        )
    except ValidationError:
        st.error("Escribe una descripción del proyecto de entre 20 y 2000 caracteres.")
        return

    api_url = getenv("ESTIMATOR_API_URL", "http://127.0.0.1:8766").rstrip("/")
    try:
        with st.spinner("Generando estimación…"):
            response = httpx.post(f"{api_url}/estimate", json=payload.model_dump(mode="json"), timeout=75)
            response.raise_for_status()
            estimate = EstimationResponse.model_validate_json(response.content)
    except httpx.RequestError:
        st.error("No se pudo conectar con FastAPI. Comprueba que el servidor esté iniciado.")
        return
    except httpx.HTTPStatusError as exc:
        messages = {
            422: "El servicio rechazó los datos del formulario.",
            502: "OpenAI no pudo generar la estimación.",
            503: "Configura OPENAI_API_KEY en el archivo .env del servidor.",
        }
        st.error(messages.get(exc.response.status_code, "El servicio de estimación devolvió un error."))
        return
    except ValidationError:
        st.error("El servicio devolvió una respuesta con un formato inesperado.")
        return

    st.subheader("Estimación")
    st.caption(f"Versión del prompt: {estimate.prompt_version}")
    st.markdown(estimate.text)


if __name__ == "__main__":
    main()

