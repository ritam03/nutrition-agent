from __future__ import annotations

from dataclasses import asdict, dataclass, field
from typing import Any

from nutrition_engine import FoodNutrients, Nutrients


@dataclass(frozen=True)
class Food:
    """One row of the foods table.

    id: core foods use a short slug ("roti"); others use "<source>:<code>" ("indb:ASC096").
    core: hand-reviewed everyday foods. They win search ties and carry portions.
    flags: quality problems; flagged non-core foods are hidden from search.
    """

    id: str
    name: str
    source: str  # indb | usda | composite
    source_ref: str
    per_100g: Nutrients
    group: str | None = None
    aliases: tuple[str, ...] = ()
    core: bool = False
    default_unit: str | None = None
    flags: tuple[str, ...] = ()
    note: str = ""

    @property
    def usable(self) -> bool:
        return self.core or not self.flags

    def nutrients(self) -> FoodNutrients:
        return FoodNutrients(self.id, self.per_100g)

    def to_json(self) -> dict[str, Any]:
        data = asdict(self)
        data["aliases"] = list(self.aliases)
        data["flags"] = list(self.flags)
        return data

    @staticmethod
    def from_json(data: dict[str, Any]) -> Food:
        return Food(**{**data, "per_100g": Nutrients(**data["per_100g"]),
                       "aliases": tuple(data["aliases"]), "flags": tuple(data["flags"])})


@dataclass(frozen=True)
class PortionRule:
    scope: str  # "*", "group:<group>" or "food:<food id>"
    unit: str
    grams: float
    note: str = ""


@dataclass(frozen=True)
class BuildReport:
    total: int
    core: int
    flagged: dict[str, int] = field(default_factory=dict)
