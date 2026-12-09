from functools import lru_cache
from typing import Annotated

from fastapi import Depends

from app.application.estimate_in_session import EstimateInSession
from app.application.estimate_project import EstimateProject
from app.config import Settings
from app.domain.ports import LLMProvider
from app.domain.sessions import SessionStore
from app.providers.openai_provider import OpenAIProvider


def get_settings() -> Settings:
    return Settings()


def get_llm(settings: Annotated[Settings, Depends(get_settings)]) -> LLMProvider:
    api_key = settings.openai_api_key.get_secret_value().strip()
    return OpenAIProvider(api_key, settings.llm_model)


@lru_cache
def get_session_store() -> SessionStore:
    return SessionStore()


def get_estimate_project(llm: Annotated[LLMProvider, Depends(get_llm)]) -> EstimateProject:
    return EstimateProject(llm)


def get_estimate_in_session(llm: Annotated[LLMProvider, Depends(get_llm)]) -> EstimateInSession:
    return EstimateInSession(llm)
