"""Draft weekly meal plans. Deterministic; safety exclusions always run first."""

from __future__ import annotations

from collections import Counter
from datetime import date, timedelta

from sqlalchemy import delete, select
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.errors import ValidationFailed
from app.models.food import Food
from app.models.recipe import MealPlan, MealPlanItem
from app.models.user import User
from app.schemas.kitchen import MealPlanItemOut, MealPlanOut
from app.services.ledger.logs import windows_for
from app.services.ledger.meal_periods import MEAL_ORDER
from app.services.nutrition.supervision import SUPERVISION_NOTICE
from app.services.nutrition.targets import current_target
from app.services.profile import ensure_profile
from app.services.recommendation import scoring
from app.services.recommendation.engine import CANDIDATE_SOURCES, Candidate, SourceContext, rank
from app.services.safety.engine import build_context

PLAN_PERIODS = ("breakfast", "lunch", "evening_snack", "dinner")
ROTATION = 7
DAYS = 7


def _candidates(ctx: SourceContext) -> list[Candidate]:
    """Recipes plus ready-to-eat catalogue foods (never raw ingredients, except fruit)."""
    out = CANDIDATE_SOURCES["cook"](ctx) if ctx.profile.can_cook is not False else []
    for c in CANDIDATE_SOURCES["log"](ctx):
        food = ctx.db.get(Food, c.food_id)
        if food is not None and (food.state in ("cooked", "prepared") or food.category == "fruit"):
            out.append(c)
    return out


def generate(db: Session, user: User, week_start: date) -> MealPlan:
    if not date(2000, 1, 1) <= week_start <= date(2100, 1, 1):
        raise ValidationFailed("week_start is out of range")
    profile = ensure_profile(db, user)
    safety_ctx = build_context(db, user)
    target = current_target(db, user.id)
    weights = dict(get_settings().reco_weights)
    windows = windows_for(db, user.id)
    enabled = {w.meal_period for w in windows if w.enabled}
    periods = [p for p in PLAN_PERIODS if not windows or p in enabled]

    notes = ["Draft plan: review it before you use it. Nutrition values may be estimates."]
    if safety_ctx.requires_supervision:
        notes.append(SUPERVISION_NOTICE)
    if target is None:
        notes.append("No daily targets yet, so meals are not matched to your needs.")

    items: list[MealPlanItem] = []
    for period in periods:
        share = scoring.MEAL_SHARES[period]
        budgets = {"kcal": 500.0, "protein_g": 15.0, "fibre_g": 6.0}
        if target is not None:
            budgets = {
                "kcal": target.energy_kcal * share,
                "protein_g": target.protein_g * share,
                "fibre_g": target.fibre_g * share,
            }
        ctx = SourceContext(db=db, user=user, profile=profile, meal_period=period, limit=ROTATION)
        ranked, _ = rank(
            _candidates(ctx),
            safety_ctx=safety_ctx,
            profile=profile,
            meal_period=period,
            budgets=budgets,
            per_meal_price_budget=None,
            recent=Counter(),
            weights=weights,
        )
        top = ranked[:ROTATION]
        if not top:
            notes.append(f"No suitable {period.replace('_', ' ')} found for your diet and allergies.")
            continue
        for day in range(DAYS):
            pick = top[day % len(top)]
            c = pick.candidate
            items.append(
                MealPlanItem(
                    date=week_start + timedelta(days=day),
                    meal_period=period,
                    recipe_id=c.recipe_id,
                    food_id=c.food_id,
                    servings=1.0,
                    details={
                        "name": c.name,
                        "serving_label": c.serving_label,
                        "nutrients": c.nutrients,
                        "confidence": c.confidence,
                        "data_source": c.data_source,
                        "warnings": pick.warnings,
                    },
                )
            )

    # Regenerating replaces the earlier draft for that week.
    old = list(
        db.scalars(
            select(MealPlan.id).where(
                MealPlan.user_id == user.id, MealPlan.week_start == week_start, MealPlan.status == "draft"
            )
        )
    )
    if old:
        db.execute(delete(MealPlanItem).where(MealPlanItem.plan_id.in_(old)))
        db.execute(delete(MealPlan).where(MealPlan.id.in_(old)))
    plan = MealPlan(user_id=user.id, week_start=week_start, status="draft", notes=notes, items=items)
    db.add(plan)
    db.commit()
    return plan


def list_plans(db: Session, user: User, week_start: date | None) -> list[MealPlan]:
    stmt = select(MealPlan).where(MealPlan.user_id == user.id).order_by(MealPlan.week_start.desc())
    if week_start is not None:
        stmt = stmt.where(MealPlan.week_start == week_start)
    return list(db.scalars(stmt))


def to_out(plan: MealPlan) -> MealPlanOut:
    order = {p: i for i, p in enumerate(MEAL_ORDER)}
    return MealPlanOut(
        id=plan.id,
        week_start=plan.week_start,
        status=plan.status,
        notes=plan.notes,
        created_at=plan.created_at,
        items=[
            MealPlanItemOut(
                id=i.id,
                date=i.date,
                meal_period=i.meal_period,  # type: ignore[arg-type]
                recipe_id=i.recipe_id,
                food_id=i.food_id,
                name=str(i.details.get("name", "")),
                servings=i.servings,
                details=i.details,
            )
            for i in sorted(plan.items, key=lambda i: (i.date, order.get(i.meal_period, 99)))
        ],
    )
