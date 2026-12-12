"""E11: nutrient calculator. Food ID + grams -> nutrients.

The engine does no lookups: callers pass per-100 g values taken from the foods table.
"""

from __future__ import annotations

from collections.abc import Iterable
from dataclasses import dataclass, fields

MAX_GRAMS_PER_ITEM = 5000.0  # guards against unit mix-ups (e.g. ml read as litres)


@dataclass(frozen=True)
class Nutrients:
    kcal: float
    protein_g: float
    carbs_g: float
    fat_g: float
    fibre_g: float
    sugar_g: float
    sodium_mg: float

    def __post_init__(self) -> None:
        for f in fields(self):
            if getattr(self, f.name) < 0:
                raise ValueError(f"{f.name} cannot be negative")

    @staticmethod
    def zero() -> Nutrients:
        return Nutrients(0, 0, 0, 0, 0, 0, 0)

    def scaled(self, factor: float) -> Nutrients:
        return Nutrients(**{f.name: getattr(self, f.name) * factor for f in fields(self)})

    def __add__(self, other: Nutrients) -> Nutrients:
        return Nutrients(**{f.name: getattr(self, f.name) + getattr(other, f.name)
                            for f in fields(self)})

    def rounded(self) -> Nutrients:
        """For display: whole kcal and mg, one decimal for grams."""
        return Nutrients(
            kcal=round(self.kcal),
            protein_g=round(self.protein_g, 1),
            carbs_g=round(self.carbs_g, 1),
            fat_g=round(self.fat_g, 1),
            fibre_g=round(self.fibre_g, 1),
            sugar_g=round(self.sugar_g, 1),
            sodium_mg=round(self.sodium_mg),
        )


@dataclass(frozen=True)
class FoodNutrients:
    food_id: str
    per_100g: Nutrients


def nutrients_for(food: FoodNutrients, grams: float) -> Nutrients:
    if not 0 <= grams <= MAX_GRAMS_PER_ITEM:
        raise ValueError(f"grams must be between 0 and {MAX_GRAMS_PER_ITEM:.0f}")
    return food.per_100g.scaled(grams / 100)


def total_nutrients(items: Iterable[Nutrients]) -> Nutrients:
    result = Nutrients.zero()
    for item in items:
        result = result + item
    return result
