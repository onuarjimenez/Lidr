from typing import Annotated

from fastapi import Depends

from app.application.estimate_project import EstimateProject
from app.bootstrap import build_estimate_project
from app.config import Settings


def get_settings() -> Settings:
    return Settings()


def get_estimate_project(
    settings: Annotated[Settings, Depends(get_settings)],
) -> EstimateProject:
    return build_estimate_project(settings)

