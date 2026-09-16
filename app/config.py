"""Configuracion de la aplicacion.

Equivalente a IOptions<T> + appsettings.json en .NET: las variables se cargan
desde .env, se validan con Pydantic y se exponen como un objeto tipado.
"""

from functools import lru_cache
from typing import Literal

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    # --- Proveedor LLM ---
    llm_provider: Literal["anthropic", "openai"] = "anthropic"
    llm_model: str = "claude-haiku-4-5-20251001"
    llm_max_tokens: int = 2000
    llm_temperature: float = 0.3

    # --- Credenciales ---
    anthropic_api_key: str = ""
    openai_api_key: str = ""

    # --- Metadatos de la API ---
    app_name: str = "Estimador CAG"
    app_version: str = "0.1.0"

    def active_api_key(self) -> str:
        """Devuelve la key del proveedor activo y falla rapido si no existe."""
        key = (
            self.anthropic_api_key
            if self.llm_provider == "anthropic"
            else self.openai_api_key
        )
        if not key:
            raise RuntimeError(
                f"Falta la API key para el proveedor '{self.llm_provider}'. "
                f"Define {self.llm_provider.upper()}_API_KEY en .env"
            )
        return key


@lru_cache
def get_settings() -> Settings:
    """Singleton de configuracion. lru_cache evita releer .env en cada request."""
    return Settings()
