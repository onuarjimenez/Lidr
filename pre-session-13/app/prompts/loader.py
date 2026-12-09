import re
from pathlib import Path

from jinja2 import Environment, FileSystemLoader, StrictUndefined
from pydantic import BaseModel

DEFAULT_PROMPT_VERSION = "v1"
SESSION_PROMPT_VERSION = "v2"

_environment = Environment(
    loader=FileSystemLoader(Path(__file__).resolve().parent),
    undefined=StrictUndefined,
    trim_blocks=True,
    lstrip_blocks=True,
    autoescape=False,
)


def render_estimation_prompt(
    request: BaseModel, version: str = DEFAULT_PROMPT_VERSION, project_metadata: dict | None = None
) -> tuple[str, str]:
    if re.fullmatch(r"v[1-9][0-9]*", version) is None:
        raise ValueError("La versión del prompt debe tener el formato v1, v2, etc.")

    directory = f"estimation/{version}"
    context = request.model_dump(mode="json")
    system = _environment.get_template(f"{directory}/system.j2").render(
        **context,
        examples_template=f"{directory}/examples.j2",
        project_metadata=project_metadata or {},
    )
    user = _environment.get_template(f"{directory}/user.j2").render(**context)
    return system, user



def render_metadata_prompt(current: dict, user: str, answer: str) -> tuple[str, str]:
    system = _environment.get_template("metadata/system.j2").render()
    content = _environment.get_template("metadata/user.j2").render(current=current, user=user, answer=answer)
    return system, content


def render_rag_prompt(description: str, chunks: list[dict]) -> tuple[str, str]:
    system = _environment.get_template("rag_estimation/v1/system.j2").render()
    user = _environment.get_template("rag_estimation/v1/user.j2").render(description=description, chunks=chunks)
    return system, user
