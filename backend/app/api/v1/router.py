from __future__ import annotations

from fastapi import APIRouter

from app import __version__
from app.api.v1 import auth, profile

api_router = APIRouter()


@api_router.get("/health", tags=["health"])
def health() -> dict[str, str]:
    return {"status": "ok", "version": __version__}


api_router.include_router(auth.router)
api_router.include_router(profile.router)
