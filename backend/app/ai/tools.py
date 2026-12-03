"""Server-side tool registry. Tools run with the caller's identity and never
expose medication or condition text. Results are sanitised and wrapped as
untrusted data before being shown to the model."""

from __future__ import annotations

import json
import re
import uuid
from collections.abc import Callable
from dataclasses import dataclass
from typing import Any

from pydantic import BaseModel, Field, ValidationError
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.ai.providers import ToolSpec
from app.core.errors import AppError
from app.models.profile import Profile, UserAllergy
from app.models.user import User
from app.schemas.common import MealPeriod
from app.services import foods as food_service
from app.services.ledger.daily import build_ledger
from app.services.ledger.parse import find_food, parse_text
from app.services.profile import supervision_for
from app.services.recommendation.engine import recommend
from app.services.safety import engine as safety

MAX_TOOL_RESULT_CHARS = 6000
_CONTROL_CHARS = re.compile(r"[\x00-\x08\x0b\x0c\x0e-\x1f\x7f]")


class NoInput(BaseModel):
    model_config = {"extra": "forbid"}


class SearchInput(BaseModel):
    query: str = Field(min_length=1, max_length=100)
    limit: int = Field(default=5, ge=1, le=10)


class RecoInput(BaseModel):
    meal_period: MealPeriod | None = None
    limit: int = Field(default=3, ge=1, le=5)


class SafetyInput(BaseModel):
    food_id: uuid.UUID | None = None
    food_name: str | None = Field(default=None, max_length=100)


class DraftInput(BaseModel):
    text: str = Field(min_length=1, max_length=500)
    meal_period: MealPeriod | None = None


@dataclass(frozen=True)
class Tool:
    spec: ToolSpec
    input_model: type[BaseModel]
    handler: Callable[[Session, User, Any], dict[str, Any]]


def _profile_summary(db: Session, user: User, _: NoInput) -> dict[str, Any]:
    profile = db.get(Profile, user.id)
    allergies = sorted(db.scalars(select(UserAllergy.allergen_code).where(UserAllergy.user_id == user.id)))
    return {
        "goal": profile.goal if profile else None,
        "diet_type": profile.diet_type if profile else None,
        "activity_level": profile.activity_level if profile else None,
        "cuisines": profile.cuisines if profile else [],
        "timezone": profile.timezone if profile else None,
        "has_allergies": allergies,
        "requires_supervision": supervision_for(db, user.id).requires_supervision,
        "onboarding_completed": bool(profile and profile.onboarding_completed_at),
    }


def _ledger(db: Session, user: User, _: NoInput) -> dict[str, Any]:
    ledger = build_ledger(db, user)
    return {
        "local_date": str(ledger.local_date),
        "consumed": ledger.consumed.model_dump(),
        "remaining": ledger.remaining.model_dump(),
        "target_kcal": ledger.target.energy_kcal if ledger.target else None,
        "restricted": ledger.target.restricted if ledger.target else None,
        "current_meal_period": ledger.current_meal_period,
        "water_ml": ledger.water_ml,
        "uncertainty": ledger.uncertainty.model_dump(),
        "guidance": ledger.guidance,
    }


def _search(db: Session, user: User, data: SearchInput) -> dict[str, Any]:
    profile = db.get(Profile, user.id)
    foods = food_service.search_foods(db, q=data.query, diet_type=profile.diet_type if profile else None)
    return {
        "foods": [
            {
                "food_id": str(f.id),
                "name": f.name,
                "kcal_per_100g": f.kcal_100g,
                "protein_per_100g": f.protein_100g,
                "confidence": f.confidence,
                "default_serving": (s.label if (s := food_service.default_serving(f)) else None),
            }
            for f in foods[: data.limit]
        ]
    }


def _recommendations(db: Session, user: User, data: RecoInput) -> dict[str, Any]:
    result = recommend(db, user, meal_period=data.meal_period, limit=data.limit)
    return {
        "meal_period": result.meal_period,
        "supervision_notice": result.supervision_notice,
        "excluded_count": result.excluded_count,
        "items": [
            {
                "name": i.name,
                "mode": i.mode,
                "kcal": i.nutrients.kcal,
                "protein_g": i.nutrients.protein_g,
                "serving": i.serving.label,
                "confidence": i.confidence,
                "reasons": i.reasons,
                "warnings": i.warnings,
            }
            for i in result.items
        ],
    }


def _safety(db: Session, user: User, data: SafetyInput) -> dict[str, Any]:
    food = None
    if data.food_id is not None:
        try:
            food = food_service.get_food(db, data.food_id)
        except AppError:
            food = None
    elif data.food_name:
        food = find_food(db, data.food_name)
    if food is None:
        return {"error": "food not found in the catalogue"}
    item = safety.item_from_food(food)
    out = safety.result_out(item, safety.evaluate(item, safety.build_context(db, user)))
    out["food_id"] = str(out["food_id"])
    return out


def _draft(db: Session, user: User, data: DraftInput) -> dict[str, Any]:
    parsed = parse_text(db, user, data.text)
    return {
        "drafts": [
            {
                "food_id": str(d.food_id),
                "name": d.name,
                "quantity": d.quantity,
                "unit": d.unit,
                "meal_period": data.meal_period or d.meal_period,
                "kcal": d.nutrients.kcal,
                "warnings": d.warnings,
            }
            for d in parsed.drafts
        ],
        "unmatched": parsed.unmatched,
    }


def _schema(model: type[BaseModel]) -> dict[str, Any]:
    schema = model.model_json_schema()
    schema.pop("title", None)
    schema.setdefault("properties", {})
    schema["additionalProperties"] = False
    return schema


def _tool(name: str, description: str, model: type[BaseModel], handler: Callable[..., dict[str, Any]]) -> Tool:
    return Tool(ToolSpec(name, description, _schema(model)), model, handler)


TOOLS: dict[str, Tool] = {
    t.spec.name: t
    for t in (
        _tool("get_profile_summary", "Non-sensitive profile summary: goal, diet, allergy codes, supervision flag.",
              NoInput, _profile_summary),
        _tool("get_daily_ledger", "Today's consumed and remaining nutrition versus the user's targets.",
              NoInput, _ledger),
        _tool("search_foods", "Search the food catalogue by name or alias (e.g. 'dahi', 'roti').",
              SearchInput, _search),
        _tool("get_recommendations", "Safety-filtered, ranked meal suggestions for a meal period.",
              RecoInput, _recommendations),
        _tool("check_food_safety", "Check one catalogue food against the user's allergies, diet and approved rules.",
              SafetyInput, _safety),
        _tool("draft_food_log", "Parse what the user ate into unsaved log drafts that the user must confirm.",
              DraftInput, _draft),
    )
}  # fmt: skip


def tool_specs() -> list[ToolSpec]:
    return [t.spec for t in TOOLS.values()]


def sanitise(text: str) -> str:
    text = _CONTROL_CHARS.sub("", text)
    # Data can never close the untrusted wrapper.
    text = re.sub(r"(?i)</?\s*untrusted[^>]*>", "[tag removed]", text)
    if len(text) > MAX_TOOL_RESULT_CHARS:
        text = text[:MAX_TOOL_RESULT_CHARS] + "...[truncated]"
    return text


def wrap_untrusted(source: str, payload: Any) -> str:
    body = sanitise(json.dumps(payload, default=str, ensure_ascii=False))
    return f'<untrusted source="{source}">{body}</untrusted>'


def run_tool(db: Session, user: User, name: str, raw_input: dict[str, Any]) -> tuple[dict[str, Any], bool]:
    """Returns (result, is_error). Never raises for model mistakes."""
    tool = TOOLS.get(name)
    if tool is None:
        return {"error": f"unknown tool {name}"}, True
    try:
        data = tool.input_model.model_validate(raw_input or {})
    except ValidationError as exc:
        return {"error": "invalid tool input", "details": [e["msg"] for e in exc.errors()]}, True
    try:
        return tool.handler(db, user, data), False
    except AppError as exc:
        return {"error": exc.message}, True
