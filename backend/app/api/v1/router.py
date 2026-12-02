from __future__ import annotations

from fastapi import APIRouter

from app import __version__
from app.api.v1 import account, admin, assistant, auth, foods, kitchen, logs, orders, profile, providers, recommendations, targets, tracking

api_router = APIRouter()


@api_router.get("/health", tags=["health"])
def health() -> dict[str, str]:
    return {"status": "ok", "version": __version__}


api_router.include_router(auth.router)
api_router.include_router(profile.router)
api_router.include_router(targets.onboarding_router)
api_router.include_router(targets.router)
api_router.include_router(foods.router)
api_router.include_router(logs.router)
api_router.include_router(logs.ledger_router)
api_router.include_router(tracking.water_router)
api_router.include_router(tracking.metrics_router)
api_router.include_router(recommendations.router)
api_router.include_router(providers.router)
api_router.include_router(orders.router)
api_router.include_router(assistant.router)
api_router.include_router(kitchen.recipes_router)
api_router.include_router(kitchen.pantry_router)
api_router.include_router(kitchen.grocery_router)
api_router.include_router(kitchen.plans_router)
api_router.include_router(account.analytics_router)
api_router.include_router(account.notifications_router)
api_router.include_router(account.privacy_router)
api_router.include_router(admin.router)
