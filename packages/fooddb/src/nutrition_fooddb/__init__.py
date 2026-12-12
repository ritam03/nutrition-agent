"""Food database: INDB + USDA, quality checks, portions, search and meal-text parsing."""

from .calculator import ItemStatus, MealEstimate, ResolvedItem, estimate_meal, resolve_item
from .database import FoodDatabase
from .models import Food, PortionRule
from .parse import ParsedItem, parse_meal_text
from .portions import PortionTable
from .search import SearchHit

__all__ = [
    "Food",
    "FoodDatabase",
    "ItemStatus",
    "MealEstimate",
    "ParsedItem",
    "PortionRule",
    "PortionTable",
    "ResolvedItem",
    "SearchHit",
    "estimate_meal",
    "parse_meal_text",
    "resolve_item",
]
