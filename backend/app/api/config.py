"""GET /config — small public flags the frontend reads at load.

Currently just ``demo_mode``: when on, the deployed instance is the public
read-only demo (disabled, prepopulated panel rendered from the latest snapshot);
when off, it's the owner's interactive instance (full editing + live preview).
"""

from typing import Annotated

from fastapi import APIRouter, Depends
from pydantic import BaseModel

from app.config import Settings, get_settings

router = APIRouter()


class AppConfig(BaseModel):
    demo_mode: bool


def _settings_dep() -> Settings:
    return get_settings()


@router.get("/config")
def config(settings: Annotated[Settings, Depends(_settings_dep)]) -> AppConfig:
    return AppConfig(demo_mode=settings.demo_mode)
