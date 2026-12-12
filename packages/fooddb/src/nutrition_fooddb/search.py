"""Alias search over the foods table: exact alias first, then fuzzy matching.

Core foods win ties and get a small boost, so "dal" finds the reviewed dal, not one of
dozens of INDB dal recipes.
"""

from collections.abc import Iterable
from dataclasses import dataclass

from rapidfuzz import fuzz, process

from .models import Food
from .text import normalize

EXACT_CORE_SCORE = 100.0
EXACT_OTHER_SCORE = 97.0
CORE_BOOST = 4.0
MIN_SCORE = 60.0


@dataclass(frozen=True)
class SearchHit:
    food: Food
    score: float  # 0-100
    matched: str


class FoodIndex:
    def __init__(self, foods: Iterable[Food]) -> None:
        self._keys: dict[str, list[Food]] = {}
        for food in foods:
            if not food.usable:
                continue
            for alias in {food.name, *food.aliases}:
                key = normalize(alias)
                if key:
                    self._keys.setdefault(key, []).append(food)
        self._choices = list(self._keys)

    def search(self, query: str, limit: int = 5) -> list[SearchHit]:
        q = normalize(query)
        if not q:
            return []
        best: dict[str, SearchHit] = {}

        def offer(food: Food, score: float, key: str) -> None:
            if food.id not in best or score > best[food.id].score:
                best[food.id] = SearchHit(food, min(score, 100.0), key)

        for food in self._keys.get(q, []):
            offer(food, EXACT_CORE_SCORE if food.core else EXACT_OTHER_SCORE, q)
        # WRatio finds candidates generously (partial matches); the score reported is a
        # whole-phrase similarity, so "everything except samosa" is not a confident samosa.
        for key, _, _ in process.extract(q, self._choices, scorer=fuzz.WRatio,
                                         limit=limit * 4, score_cutoff=MIN_SCORE):
            score = fuzz.token_sort_ratio(q, key)
            for food in self._keys[key]:
                # Never let a fuzzy match outrank an exact one.
                offer(food, min(score + (CORE_BOOST if food.core else 0.0), 96.0), key)
        hits = sorted(best.values(), key=lambda h: (-h.score, not h.food.core, h.food.name))
        return hits[:limit]
