"""Health endpoint: reports Ollama connectivity and model presence."""

from __future__ import annotations

from fastapi import APIRouter

from .. import ollama_client
from ..config import settings
from ..models import HealthOut

router = APIRouter(tags=["health"])


@router.get("/health", response_model=HealthOut)
def health() -> HealthOut:
    """Never raises: reports ``ollama_reachable=false`` when Ollama is down."""
    info = ollama_client.check_connectivity()
    return HealthOut(
        status="ok",
        ollama_reachable=info["reachable"],
        gen_model=settings.gen_model,
        embed_model=settings.embed_model,
        models_present={
            settings.gen_model: info["gen_present"],
            settings.embed_model: info["embed_present"],
        },
    )
