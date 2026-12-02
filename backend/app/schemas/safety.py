from __future__ import annotations

import uuid
from typing import Literal

from app.schemas.common import ResponseSchema


class SafetyResultOut(ResponseSchema):
    food_id: uuid.UUID | None
    name: str
    verdict: Literal["exclude", "warn", "ok"]
    excluded: bool
    reasons: list[str]
    warnings: list[str]
    matched_allergens: list[str]
    allergen_status: Literal["declared", "unknown"]
    escalate: bool
    summary: str
    disclaimer: str
