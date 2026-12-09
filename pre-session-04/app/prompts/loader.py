import re
from pathlib import Path

from jinja2 import Environment, FileSystemLoader, StrictUndefined

from app.schemas import EstimationRequest

DEFAULT_PROMPT_VERSION = "v1"

_environment = Environment(
    loader=FileSystemLoader(Path(__file__).resolve().parent),
    undefined=StrictUndefined,
    trim_blocks=True,
    lstrip_blocks=True,
    autoescape=False,
)


def render_estimation_prompt(
    request: EstimationRequest, version: str = DEFAULT_PROMPT_VERSION
) -> tuple[str, str]:
    if re.fullmatch(r"v[1-9][0-9]*", version) is None:
        raise ValueError("La versión del prompt debe tener el formato v1, v2, etc.")

    directory = f"estimation/{version}"
    context = request.model_dump(mode="json")
    system = _environment.get_template(f"{directory}/system.j2").render(
        **context, examples_template=f"{directory}/examples.j2"
    )
    user = _environment.get_template(f"{directory}/user.j2").render(**context)
    return system, user

