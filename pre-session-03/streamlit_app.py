from collections.abc import AsyncIterator
from contextlib import aclosing
from time import perf_counter

import streamlit as st

from app.application.estimate_project import build_system_prompt
from app.bootstrap import build_estimate_project
from app.config import Settings
from app.context.examples import ESTIMATION_EXAMPLES
from app.domain.errors import ProviderError


async def stream_estimation(settings: Settings, transcription: str) -> AsyncIterator[str]:
    started = perf_counter()
    estimate_project = build_estimate_project(settings)
    async with aclosing(estimate_project.stream(transcription)) as events:
        async for event in events:
            if isinstance(event, str):
                yield event
            else:
                st.session_state.last_call = (event, perf_counter() - started)


def show_context() -> None:
    with st.sidebar:
        st.header("Contexto CAG")
        with st.expander("Prompt de sistema activo"):
            st.code(build_system_prompt(), language=None)

        for index, example in enumerate(ESTIMATION_EXAMPLES, start=1):
            with st.expander(f"Estimación histórica {index}"):
                st.write(example["meeting_summary"])
                st.markdown(example["estimation"])

        st.subheader("Última estimación completa")
        last_call = st.session_state.get("last_call")
        if last_call is None:
            st.caption("Las métricas aparecerán cuando termine una estimación.")
            return

        usage, elapsed = last_call
        st.write(f"Modelo: {usage.model}")
        st.metric("Tokens de entrada", usage.input_tokens)
        st.metric("Tokens de salida", usage.output_tokens)
        st.metric("Tiempo de respuesta", f"{elapsed:.2f} s")


def main() -> None:
    st.set_page_config(page_title="Estimador CAG")
    st.title("Estimador de software")
    st.caption("Pega una transcripción de reunión para generar una estimación con OpenAI.")
    settings = Settings()
    has_key = bool(settings.openai_api_key.get_secret_value().strip())
    if not has_key:
        st.warning("Configura OPENAI_API_KEY en .env y recarga esta página.")

    history = st.session_state.setdefault("messages", [])
    for role, text, error in history:
        with st.chat_message(role):
            if text:
                st.markdown(text)
            if error:
                st.error(error)

    submission = st.chat_input("Pega una transcripción de reunión", disabled=not has_key)
    if submission and submission.strip():
        transcription = submission.strip()
        history.append(("user", transcription, None))
        with st.chat_message("user"):
            st.markdown(transcription)

        chunks = []

        async def render_chunks() -> AsyncIterator[str]:
            async with aclosing(stream_estimation(settings, transcription)) as stream:
                async for chunk in stream:
                    chunks.append(chunk)
                    yield chunk

        error = None
        with st.chat_message("assistant"):
            try:
                st.write_stream(render_chunks())
            except ProviderError as exc:
                error = str(exc)
                st.error(error)
        history.append(("assistant", "".join(chunks), error))

    show_context()


if __name__ == "__main__":
    main()

