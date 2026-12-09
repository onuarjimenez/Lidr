from pathlib import Path

from pydantic import Field, SecretStr
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=Path(__file__).resolve().parents[1] / ".env",
        env_file_encoding="utf-8",
        env_ignore_empty=True,
        extra="ignore",  # el .env puede tener variables de otras herramientas
    )

    openai_api_key: SecretStr = SecretStr("")
    database_url: str = "postgresql+asyncpg://estimator:estimator@127.0.0.1:5433/estimator"
    rerank_enabled: bool = False
    reranker_model: str = "cross-encoder/mmarco-mMiniLMv2-L12-H384-v1"
    recall_k: int = Field(default=50, ge=5, le=200)
    rrf_k: int = Field(default=60, ge=1)
    agent_model: str = "gpt-5"
    agent_reasoning_effort: str = "medium"
    agent_max_iterations: int = Field(default=15, ge=1, le=30)
    confidence_threshold: float = Field(default=0.5, ge=0, le=1)  # below this, a person reviews the estimate
    llm_model: str = "gpt-6-luna"
    max_turns: int = Field(default=6, ge=1, le=50)

