from __future__ import annotations

import uuid
from typing import Annotated

from fastapi import APIRouter, Body, Depends, Query, Request, status

from app.api.deps import DbSession, client_ip, require_roles
from app.api.pagination import PageParams, page_params
from app.core.errors import ValidationFailed
from app.models.admin import AIUsage, AuditLog, FeatureFlag, SafetyRule
from app.models.food import Food
from app.models.user import User
from app.schemas.admin import (
    AdminFoodIn,
    AdminFoodOut,
    AdminFoodPatch,
    AIUsageOut,
    AuditLogOut,
    FeatureFlagIn,
    FeatureFlagOut,
    SafetyRuleIn,
    SafetyRuleOut,
)
from app.schemas.common import Page
from app.services import admin as service

router = APIRouter(prefix="/admin", tags=["admin"])

Admin = Annotated[User, Depends(require_roles("admin"))]
Reviewer = Annotated[User, Depends(require_roles("clinical_reviewer"))]
RuleReader = Annotated[User, Depends(require_roles("admin", "clinical_reviewer"))]
Paging = Annotated[PageParams, Depends(page_params)]


@router.get("/foods", response_model=Page[AdminFoodOut])
def list_foods(
    _: Admin, db: DbSession, paging: Paging, q: Annotated[str | None, Query(max_length=100)] = None
) -> Page[AdminFoodOut]:
    foods = service.list_foods(db, q)
    return Page[AdminFoodOut](
        items=[AdminFoodOut.model_validate(f) for f in paging.slice(foods)],
        page=paging.page,
        page_size=paging.page_size,
        total=len(foods),
    )


@router.post("/foods", response_model=AdminFoodOut, status_code=status.HTTP_201_CREATED)
def create_food(body: AdminFoodIn, request: Request, admin: Admin, db: DbSession) -> Food:
    return service.create_food(db, admin, body, client_ip(request))


@router.patch("/foods", response_model=AdminFoodOut)
def patch_food_by_body(body: AdminFoodPatch, request: Request, admin: Admin, db: DbSession) -> Food:
    if body.id is None:
        raise ValidationFailed("id is required")
    return service.update_food(db, admin, body.id, body, client_ip(request))


@router.patch("/foods/{food_id}", response_model=AdminFoodOut)
def patch_food(food_id: uuid.UUID, body: AdminFoodPatch, request: Request, admin: Admin, db: DbSession) -> Food:
    if body.id is not None and body.id != food_id:
        raise ValidationFailed("id in the body does not match the URL")
    return service.update_food(db, admin, food_id, body, client_ip(request))


@router.get("/safety-rules", response_model=list[SafetyRuleOut])
def list_rules(_: RuleReader, db: DbSession) -> list[SafetyRule]:
    return service.list_rules(db)


@router.post("/safety-rules", response_model=SafetyRuleOut, status_code=status.HTTP_201_CREATED)
def create_rule(body: SafetyRuleIn, request: Request, admin: Admin, db: DbSession) -> SafetyRule:
    return service.create_rule(db, admin, body, client_ip(request))


@router.post("/safety-rules/{rule_id}/approve", response_model=SafetyRuleOut)
def approve_rule(rule_id: uuid.UUID, request: Request, reviewer: Reviewer, db: DbSession) -> SafetyRule:
    return service.approve_rule(db, reviewer, rule_id, client_ip(request))


@router.get("/feature-flags", response_model=list[FeatureFlagOut])
def list_flags(_: Admin, db: DbSession) -> list[FeatureFlag]:
    return service.list_flags(db)


@router.put("/feature-flags", response_model=list[FeatureFlagOut])
def put_flags(
    body: Annotated[list[FeatureFlagIn], Body(min_length=1, max_length=100)],
    request: Request,
    admin: Admin,
    db: DbSession,
) -> list[FeatureFlag]:
    return service.put_flags(db, admin, body, client_ip(request))


@router.get("/audit-logs", response_model=Page[AuditLogOut])
def audit_logs(_: Admin, db: DbSession, paging: Paging) -> Page[AuditLogOut]:
    rows, total = service.page_of(db, AuditLog, paging.page, paging.page_size)
    return Page[AuditLogOut](
        items=[
            AuditLogOut(
                id=r.id, actor_user_id=r.actor_user_id, action=r.action, entity=r.entity, entity_id=r.entity_id,
                metadata=r.meta, created_at=r.created_at,
            )
            for r in rows
        ],
        page=paging.page, page_size=paging.page_size, total=total,
    )  # fmt: skip


@router.get("/ai-usage", response_model=Page[AIUsageOut])
def ai_usage(_: Admin, db: DbSession, paging: Paging) -> Page[AIUsageOut]:
    rows, total = service.page_of(db, AIUsage, paging.page, paging.page_size)
    return Page[AIUsageOut](
        items=[AIUsageOut.model_validate(r) for r in rows], page=paging.page, page_size=paging.page_size, total=total
    )


@router.get("/stats")
def stats(_: Admin, db: DbSession) -> dict[str, int]:
    return service.stats(db)
