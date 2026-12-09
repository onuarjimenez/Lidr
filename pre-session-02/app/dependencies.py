from typing import Annotated

from fastapi import Depends

from app.application.estimate_project import EstimateProject
from app.config import Settings
from app.providers.openai_provider import OpenAIProvider


def get_settings() -> Settings:
    return Settings()


def get_estimate_project(
    settings: Annotated[Settings, Depends(get_settings)],
) -> EstimateProject:
    api_key = settings.openai_api_key.get_secret_value().strip()
    return EstimateProject(OpenAIProvider(api_key, settings.llm_model))

