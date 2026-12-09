from app.application.estimate_project import EstimateProject
from app.config import Settings
from app.providers.openai_provider import OpenAIProvider


def build_estimate_project(settings: Settings) -> EstimateProject:
    api_key = settings.openai_api_key.get_secret_value().strip()
    return EstimateProject(OpenAIProvider(api_key, settings.llm_model))

