from typing import Annotated

from fastapi import APIRouter, Depends, Query
from nutrition_fooddb import ItemStatus, estimate_meal

from ..auth import CurrentUser, current_user
from ..schemas import EstimateIn, FoodHit, LogItemOut, NutrientsOut, Unresolved
from ..services import get_food_db, nutrients_out

router = APIRouter(prefix="/v1", tags=["foods"])


@router.get("/foods/search", response_model=list[FoodHit])
def search_foods(q: Annotated[str, Query(min_length=1, max_length=100)],
                 limit: Annotated[int, Query(ge=1, le=20)] = 8,
                 _: CurrentUser = Depends(current_user)) -> list[FoodHit]:
    db = get_food_db()
    return [FoodHit(id=h.food.id, name=h.food.name, score=round(h.score, 1), core=h.food.core,
                    default_unit=h.food.default_unit, units=db.portions.units_for(h.food),
                    kcal_per_100g=round(h.food.per_100g.kcal, 1))
            for h in db.search(q, limit)]


@router.post("/meals/estimate")
def estimate(body: EstimateIn, _: CurrentUser = Depends(current_user)) -> dict:
    """Preview what a log would record, without saving it."""
    est = estimate_meal(get_food_db(), body.text)
    items = [LogItemOut(id=n, food_id=r.food.id, food_name=r.food.name,
                        quantity=r.parsed.quantity, unit=r.unit, grams=round(r.grams, 1),
                        kcal=round(r.nutrients.kcal, 1),
                        protein_g=round(r.nutrients.protein_g, 1), estimated=False)
             for n, r in enumerate(est.items)
             if r.status is ItemStatus.OK and r.food and r.unit and r.grams and r.nutrients]
    unresolved = [Unresolved(text=r.parsed.raw, reason=r.status.value,
                             candidates=[h.food.id for h in r.candidates])
                  for r in est.unresolved]
    total: NutrientsOut = nutrients_out(est.total)
    return {"items": items, "total": total, "unresolved": unresolved}
