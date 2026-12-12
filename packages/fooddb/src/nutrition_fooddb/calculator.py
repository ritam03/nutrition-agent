"""Meal text -> foods, grams and nutrients. Every number comes from the foods table via the
engine's nutrient calculator (E11); nothing here invents a value."""

from dataclasses import dataclass, field
from enum import StrEnum

from nutrition_engine import Nutrients, nutrients_for, total_nutrients

from .database import FoodDatabase
from .models import Food
from .parse import ParsedItem, parse_meal_text
from .search import SearchHit

# Below this search score we ask the user instead of guessing.
CONFIDENT_MATCH = 85.0


class ItemStatus(StrEnum):
    OK = "ok"
    UNKNOWN_FOOD = "unknown_food"  # no confident match: ask, or estimate from ingredients
    NEEDS_UNIT = "needs_unit"  # food found, but no portion for that unit


@dataclass(frozen=True)
class ResolvedItem:
    parsed: ParsedItem
    status: ItemStatus
    food: Food | None = None
    unit: str | None = None
    grams: float | None = None
    nutrients: Nutrients | None = None
    match_score: float = 0.0
    candidates: tuple[SearchHit, ...] = ()


@dataclass(frozen=True)
class MealEstimate:
    items: tuple[ResolvedItem, ...]
    total: Nutrients
    unresolved: tuple[ResolvedItem, ...] = field(default=())


def resolve_item(db: FoodDatabase, item: ParsedItem) -> ResolvedItem:
    hits = tuple(db.search(item.food_text))
    if not hits or hits[0].score < CONFIDENT_MATCH:
        return ResolvedItem(item, ItemStatus.UNKNOWN_FOOD, candidates=hits)
    food = hits[0].food
    unit = item.unit or food.default_unit
    per_unit = db.portions.grams_per_unit(food, unit) if unit else None
    # "paneer" alone must not become 1 g of paneer: weight units need a number.
    weight_without_amount = unit in ("g", "ml") and not item.quantity_given
    if per_unit is None or weight_without_amount:
        return ResolvedItem(item, ItemStatus.NEEDS_UNIT, food=food, unit=unit,
                            match_score=hits[0].score, candidates=hits)
    grams = per_unit * item.quantity
    return ResolvedItem(item, ItemStatus.OK, food=food, unit=unit, grams=grams,
                        nutrients=nutrients_for(food.nutrients(), grams),
                        match_score=hits[0].score, candidates=hits)


def estimate_meal(db: FoodDatabase, text: str) -> MealEstimate:
    items = tuple(resolve_item(db, p) for p in parse_meal_text(text))
    total = total_nutrients(i.nutrients for i in items if i.nutrients is not None)
    unresolved = tuple(i for i in items if i.status is not ItemStatus.OK)
    return MealEstimate(items, total, unresolved)
