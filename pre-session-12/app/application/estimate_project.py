from app.domain.ports import ChatMessage, LLMProvider
from app.prompts.loader import DEFAULT_PROMPT_VERSION, render_estimation_prompt
from app.schemas import EstimationRequest, EstimationResponse


class EstimateProject:
    def __init__(self, llm: LLMProvider) -> None:
        self._llm = llm

    async def execute(self, request: EstimationRequest) -> EstimationResponse:
        system, user = render_estimation_prompt(request, version=DEFAULT_PROMPT_VERSION)
        completion = await self._llm.complete([ChatMessage("system", system), ChatMessage("user", user)])
        return EstimationResponse(text=completion.text, prompt_version=DEFAULT_PROMPT_VERSION)
