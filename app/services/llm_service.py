"""Capa de servicio: construccion del prompt CAG y llamada al LLM.

Este modulo es el unico punto del sistema que conoce el SDK del proveedor.
El router no sabe si detras hay Anthropic, OpenAI o un modelo local.
"""

from dataclasses import dataclass

from app.config import Settings
from app.context.examples import ESTIMATION_EXAMPLES, render_examples

SYSTEM_PROMPT_TEMPLATE = """Eres un estimador de software senior con 20 anos de experiencia \
en proyectos de desarrollo a medida. Tu trabajo es leer la transcripcion de una reunion con \
cliente y producir una estimacion de esfuerzo realista, defendible ante el cliente y ante el \
equipo que va a ejecutarla.

<estimaciones_previas>
A continuacion tienes estimaciones que este equipo ha producido en proyectos anteriores. \
Son tu referencia de calibracion: usalas para mantener coherencia en el formato, en el nivel \
de granularidad del desglose y en el orden de magnitud de las horas por tipo de tarea.

{ejemplos}
</estimaciones_previas>

<instrucciones>
1. Identifica los requisitos explicitos de la transcripcion y sepáralos de los implicitos.
2. Desglosa el trabajo en tareas concretas con horas. Usa una granularidad similar a la de los \
ejemplos: ni una sola linea "desarrollo", ni cincuenta micro-tareas.
3. Calcula el total, recomienda composicion de equipo y estima duracion en semanas.
4. Declara explicitamente los SUPUESTOS que has tenido que asumir. Si la transcripcion es \
ambigua, no inventes certeza: registra el supuesto.
5. Declara los RIESGOS con nivel (Alto/Medio/Bajo) y su impacto en la estimacion.
6. Si el plazo que pide el cliente es incompatible con tu estimacion, dilo de forma directa.
</instrucciones>

<formato_salida>
Markdown. Misma estructura que los ejemplos: titulo, tabla de desglose, totales en negrita, \
seccion de supuestos y seccion de riesgos. No anadas preambulo ni comentarios fuera de la \
estimacion.
</formato_salida>"""

# Precio USD por millon de tokens. Solo para el campo informativo del response.
PRICING = {
    "claude-haiku-4-5-20251001": {"input": 1.00, "output": 5.00},
    "claude-haiku-4-5": {"input": 1.00, "output": 5.00},
    "gpt-4o-mini": {"input": 0.15, "output": 0.60},
}


@dataclass
class EstimationResult:
    estimation: str
    model: str
    provider: str
    input_tokens: int
    output_tokens: int
    estimated_cost_usd: float
    context_examples: int


def build_system_prompt() -> str:
    """Inyecta el contexto estatico en el system prompt. El corazon del CAG."""
    return SYSTEM_PROMPT_TEMPLATE.format(ejemplos=render_examples())


def _estimate_cost(model: str, input_tokens: int, output_tokens: int) -> float:
    precio = PRICING.get(model)
    if not precio:
        return 0.0
    coste = (input_tokens * precio["input"] + output_tokens * precio["output"]) / 1_000_000
    return round(coste, 6)


async def _call_anthropic(
    settings: Settings, system_prompt: str, transcription: str
) -> EstimationResult:
    from anthropic import AsyncAnthropic

    client = AsyncAnthropic(api_key=settings.active_api_key())
    # anthropic>=1.x elimino el parametro `temperature` de messages.create.
    resp = await client.messages.create(
        model=settings.llm_model,
        max_tokens=settings.llm_max_tokens,
        system=system_prompt,
        messages=[{"role": "user", "content": transcription}],
    )
    texto = "".join(b.text for b in resp.content if b.type == "text")
    return EstimationResult(
        estimation=texto,
        model=resp.model,
        provider="anthropic",
        input_tokens=resp.usage.input_tokens,
        output_tokens=resp.usage.output_tokens,
        estimated_cost_usd=_estimate_cost(
            resp.model, resp.usage.input_tokens, resp.usage.output_tokens
        ),
        context_examples=len(ESTIMATION_EXAMPLES),
    )


async def _call_openai(
    settings: Settings, system_prompt: str, transcription: str
) -> EstimationResult:
    from openai import AsyncOpenAI

    client = AsyncOpenAI(api_key=settings.active_api_key())
    resp = await client.chat.completions.create(
        model=settings.llm_model,
        max_tokens=settings.llm_max_tokens,
        temperature=settings.llm_temperature,
        messages=[
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": transcription},
        ],
    )
    return EstimationResult(
        estimation=resp.choices[0].message.content or "",
        model=resp.model,
        provider="openai",
        input_tokens=resp.usage.prompt_tokens,
        output_tokens=resp.usage.completion_tokens,
        estimated_cost_usd=_estimate_cost(
            resp.model, resp.usage.prompt_tokens, resp.usage.completion_tokens
        ),
        context_examples=len(ESTIMATION_EXAMPLES),
    )


async def generate_estimation(
    transcription: str, settings: Settings
) -> EstimationResult:
    """Punto de entrada del servicio. Unico lugar donde se decide el proveedor."""
    system_prompt = build_system_prompt()

    if settings.llm_provider == "anthropic":
        return await _call_anthropic(settings, system_prompt, transcription)
    if settings.llm_provider == "openai":
        return await _call_openai(settings, system_prompt, transcription)

    raise ValueError(f"Proveedor LLM no soportado: {settings.llm_provider}")
