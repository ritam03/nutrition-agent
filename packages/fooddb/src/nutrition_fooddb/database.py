import json
from collections.abc import Iterable
from pathlib import Path

from .models import Food, PortionRule
from .portions import PortionTable
from .search import FoodIndex, SearchHit

FORMAT_VERSION = 1


class FoodDatabase:
    """The foods table plus portions, searchable. Built by build.py, loaded from JSON."""

    def __init__(self, foods: Iterable[Food], portions: PortionTable) -> None:
        self.foods = {f.id: f for f in foods}
        self.portions = portions
        self._index = FoodIndex(self.foods.values())

    def get(self, food_id: str) -> Food:
        return self.foods[food_id]

    def search(self, query: str, limit: int = 5) -> list[SearchHit]:
        return self._index.search(query, limit)

    def save(self, path: Path) -> None:
        path.parent.mkdir(parents=True, exist_ok=True)
        data = {
            "format_version": FORMAT_VERSION,
            "foods": [f.to_json() for f in self.foods.values()],
            "portions": [r.__dict__ for r in self.portions.rules],
        }
        path.write_text(json.dumps(data, ensure_ascii=False, indent=1), encoding="utf-8")

    @staticmethod
    def load(path: Path) -> "FoodDatabase":
        data = json.loads(path.read_text(encoding="utf-8"))
        if data.get("format_version") != FORMAT_VERSION:
            raise ValueError(f"{path} has an old format; rebuild it with fooddb-build")
        return FoodDatabase((Food.from_json(f) for f in data["foods"]),
                            PortionTable(PortionRule(**r) for r in data["portions"]))
