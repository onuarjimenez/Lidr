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
    llm_model: str = "gpt-6-luna"
    max_turns: int = Field(default=6, ge=1, le=50)

