"""Glue between stored rows, the food database and the engine. No numbers are made up here:
nutrients come from the foods table via the engine, targets from compute_targets."""

import dataclasses
import enum
from datetime import date, datetime
from functools import lru_cache
from types import MappingProxyType
from typing import Any
from zoneinfo import ZoneInfo

from fastapi import HTTPException, status
from nutrition_engine import (
    ActivityLevel,
    Condition,
    Gender,
    Goal,
    GoalType,
    HealthScreen,
    Nutrients,
    Pace,
    Person,
    nutrients_for,
)
from nutrition_fooddb import Food, FoodDatabase
from sqlalchemy import select
from sqlalchemy.orm import Session

from . import models as m
from .schemas import GoalIn, NutrientsOut
from .settings import settings


def today() -> date:
    return datetime.now(ZoneInfo(settings.timezone)).date()


@lru_cache
def get_food_db() -> FoodDatabase:
    if not settings.foods_json.exists():
        raise RuntimeError(f"{settings.foods_json} missing: run fooddb-download && fooddb-build")
    return FoodDatabase.load(settings.foods_json)


def food_or_404(db: FoodDatabase, food_id: str) -> Food:
    food = db.foods.get(food_id)
    if food is None or not food.usable:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, f"unknown food {food_id!r}")
    return food


def portion(db: FoodDatabase, food: Food, quantity: float,
            unit: str | None) -> tuple[str, float, Nutrients]:
    """quantity x unit -> (unit, grams, nutrients), or 422 if the unit doesn't fit the food."""
    unit = unit or food.default_unit
    per_unit = db.portions.grams_per_unit(food, unit) if unit else None
    if per_unit is None:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT,
                            f"{food.name}: unit {unit!r} not known; use one of "
                            f"{db.portions.units_for(food)}")
    grams = per_unit * quantity
    try:
        return unit, grams, nutrients_for(food.nutrients(), grams)
    except ValueError as err:  # more than the engine's per-item limit
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT,
                            f"{food.name}: {quantity:g} {unit} is too much for one item") \
            from err


def nutrients_out(n: Nutrients) -> NutrientsOut:
    r = n.rounded()
    return NutrientsOut(**dataclasses.asdict(r))


# --- Engine inputs from stored data ------------------------------------------------------

def latest_weight(session: Session, user_id: Any) -> m.WeighIn | None:
    return session.scalars(select(m.WeighIn).where(m.WeighIn.user_id == user_id)
                           .order_by(m.WeighIn.date.desc()).limit(1)).first()


def latest_profile(session: Session, user_id: Any) -> m.FoodProfile | None:
    return session.scalars(select(m.FoodProfile).where(m.FoodProfile.user_id == user_id)
                           .order_by(m.FoodProfile.version.desc()).limit(1)).first()


def person_for(user: m.User, weight_kg: float, profile: m.FoodProfile | None) -> Person:
    lifestyle = (profile.data.get("lifestyle") if profile else None) or {}
    activity = lifestyle.get("activity")
    # Unknown activity: assume sedentary, the most cautious level.
    return Person(
        age=user.age,
        gender=Gender(user.gender),
        height_cm=user.height_cm,
        weight_kg=weight_kg,
        activity=ActivityLevel(activity) if activity else ActivityLevel.SEDENTARY,
        activity_unsure=bool(lifestyle.get("activity_unsure")),
    )


def health_for(profile: m.FoodProfile | None) -> HealthScreen:
    h = (profile.data.get("health") if profile else None) or {}
    return HealthScreen(
        pregnant=bool(h.get("pregnant")),
        breastfeeding=bool(h.get("breastfeeding")),
        conditions=frozenset(Condition(c) for c in h.get("conditions", [])),
        weight_affecting_medication=bool(h.get("weight_affecting_medication")),
        disordered_eating_signs=bool(h.get("disordered_eating_signs")),
    )


def engine_goal(goal: GoalIn, on: date) -> Goal:
    days = (goal.target_date - on).days if goal.target_date else None
    if days is not None and days < 1:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT,
                            "target_date must be in the future")
    return Goal(GoalType(goal.type), target_weight_kg=goal.target_kg, deadline_days=days,
                pace=Pace(goal.pace) if goal.pace else None)


def to_jsonable(value: Any) -> Any:
    """Engine dataclasses (with enums and read-only mappings) -> plain JSON values."""
    if dataclasses.is_dataclass(value) and not isinstance(value, type):
        return {f.name: to_jsonable(getattr(value, f.name)) for f in dataclasses.fields(value)}
    if isinstance(value, dict | MappingProxyType):
        return {str(k): to_jsonable(v) for k, v in value.items()}
    if isinstance(value, list | tuple | frozenset | set):
        return [to_jsonable(v) for v in value]
    if isinstance(value, enum.Enum):
        return value.value
    return value
