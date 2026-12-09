from enum import StrEnum

from pydantic import BaseModel, Field, field_validator

from app.domain.sessions import ProjectMetadata


class ProjectType(StrEnum):
    MOBILE_APP = "mobile_app"
    WEB_SAAS = "web_saas"
    INTERNAL_TOOL = "internal_tool"
    DATA_PIPELINE = "data_pipeline"


class DetailLevel(StrEnum):
    SUMMARY = "summary"
    MEDIUM = "medium"
    DETAILED = "detailed"


class OutputFormat(StrEnum):
    PHASES_TABLE = "phases_table"
    LINE_ITEMS = "line_items"
    NARRATIVE = "narrative"


class EstimationRequest(BaseModel):
    description: str = Field(min_length=20, max_length=2000)
    project_type: ProjectType
    detail_level: DetailLevel
    output_format: OutputFormat

    @field_validator("description")
    @classmethod
    def validate_description(cls, value: str) -> str:
        if len(value.strip()) < 20:
            raise ValueError("La descripción debe contener al menos 20 caracteres sin contar espacios exteriores.")
        return value


class EstimationResponse(BaseModel):
    text: str
    prompt_version: str



class SessionTurn(BaseModel):
    """Un turno ya validado: transcripción más el texto de los adjuntos."""

    description: str
    project_type: ProjectType
    detail_level: DetailLevel
    output_format: OutputFormat


class SessionCreated(BaseModel):
    session_id: str


class SessionSnapshot(BaseModel):
    """Estado de depuración. Resumen, anclas y tier no están implementados."""

    message_count: int
    anchors: list[str] = []
    anchors_count: int = 0
    summary: str = ""
    summary_chars: int = 0
    last_resolved_tier: str = "none"
    project_metadata: ProjectMetadata
    last_turn: dict | None


class SessionEstimationResponse(EstimationResponse):
    project_metadata: ProjectMetadata
    metadata_updated: bool
