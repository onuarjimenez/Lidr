from typing import Annotated

from pydantic import BaseModel, StringConstraints


class EstimationRequest(BaseModel):
    transcription: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1)]


class EstimationResponse(BaseModel):
    estimation: str
    model: str
    provider: str

