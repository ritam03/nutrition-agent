"""Household unit -> grams. Lookup order: this food, then its group, then the global default."""

import csv
from collections.abc import Iterable
from pathlib import Path

from .models import Food, PortionRule
from .units import UNITS


class PortionTable:
    def __init__(self, rules: Iterable[PortionRule]) -> None:
        self.rules = list(rules)
        self._by_key: dict[tuple[str, str], float] = {}
        for r in self.rules:
            if r.unit not in UNITS:
                raise ValueError(f"unknown unit {r.unit!r} in portion rule {r}")
            if r.grams <= 0:
                raise ValueError(f"portion grams must be positive: {r}")
            self._by_key[(r.scope, r.unit)] = r.grams

    @staticmethod
    def load(path: Path) -> "PortionTable":
        with path.open(encoding="utf-8", newline="") as f:
            return PortionTable(PortionRule(r["scope"], r["unit"], float(r["grams"]),
                                            r.get("note") or "") for r in csv.DictReader(f))

    def grams_per_unit(self, food: Food, unit: str) -> float | None:
        for scope in (f"food:{food.id}", f"group:{food.group}", "*"):
            grams = self._by_key.get((scope, unit))
            if grams is not None:
                return grams
        return None

    def units_for(self, food: Food) -> list[str]:
        return [u for u in UNITS if self.grams_per_unit(food, u) is not None]
