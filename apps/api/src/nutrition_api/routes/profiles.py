"""FoodProfile: the structured result of the onboarding interview (F1.2).

M4's interview agent posts here. Each meal item is matched to the foods table with a
portion in grams; items it can't match are listed for the plan step to estimate.
"""

from fastapi import APIRouter, Depends, HTTPException, status
from nutrition_fooddb import FoodDatabase
from nutrition_fooddb.calculator import CONFIDENT_MATCH
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from .. import models as m
from ..auth import CurrentUser, current_user
from ..db import get_session
from ..schemas import FoodProfileIn, FoodProfileOut, ProfileItemIn, ProfileItemOut
from ..services import get_food_db, latest_profile
from .me import user_or_404

router = APIRouter(prefix="/v1/profiles", tags=["profiles"])


def _match_item(db: FoodDatabase, item: ProfileItemIn) -> m.ProfileMealItem:
    row = m.ProfileMealItem(slot=item.slot.value, day_type=item.day_type.value,
                            food_text=item.food_text, quantity=item.quantity, unit=item.unit,
                            confidence=item.confidence)
    food = db.foods.get(item.food_id) if item.food_id else None
    if food is None or not food.usable:
        hits = db.search(item.food_text, limit=1)
        food = hits[0].food if hits and hits[0].score >= CONFIDENT_MATCH else None
        if hits and food is not None:
            row.confidence = min(row.confidence, hits[0].score / 100)
    if food is None:
        return row  # unmatched: the plan step estimates it
    unit = item.unit or food.default_unit
    per_unit = db.portions.grams_per_unit(food, unit) if unit else None
    row.food_id, row.unit = food.id, unit
    if per_unit is not None and not (unit in ("g", "ml") and item.quantity is None):
        row.quantity = item.quantity or 1.0
        row.grams = per_unit * row.quantity
        if item.quantity is None:  # "I have roti" with no count: assumed one portion
            row.confidence = min(row.confidence, 0.5)
    return row


def profile_out(profile: m.FoodProfile) -> FoodProfileOut:
    return FoodProfileOut(
        id=profile.id, version=profile.version, created_at=profile.created_at,
        data=profile.data, items=[ProfileItemOut.model_validate(i) for i in profile.items],
        unmatched=[i.food_text for i in profile.items if i.food_id is None])


@router.post("", response_model=FoodProfileOut, status_code=status.HTTP_201_CREATED)
def create_profile(body: FoodProfileIn, me: CurrentUser = Depends(current_user),
                   session: Session = Depends(get_session)) -> FoodProfileOut:
    return profile_out(save_profile(session, me, body))


def save_profile(session: Session, me: CurrentUser, body: FoodProfileIn) -> m.FoodProfile:
    """Match items to foods and store a new profile version (also used by the interview)."""
    user_or_404(session, me)
    if body.conversation_id is not None:
        conv = session.get(m.Conversation, body.conversation_id)
        if conv is None or conv.user_id != me.id:
            raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, "unknown conversation")
    version = (session.scalar(select(func.max(m.FoodProfile.version))
                              .where(m.FoodProfile.user_id == me.id)) or 0) + 1
    db = get_food_db()
    data = body.model_dump(mode="json", exclude={"items", "conversation_id"})
    profile = m.FoodProfile(user_id=me.id, version=version, data=data,
                            conversation_id=body.conversation_id,
                            items=[_match_item(db, i) for i in body.items])
    session.add(profile)
    session.commit()
    session.refresh(profile)
    return profile


@router.get("/latest", response_model=FoodProfileOut)
def get_latest(me: CurrentUser = Depends(current_user),
               session: Session = Depends(get_session)) -> FoodProfileOut:
    profile = latest_profile(session, me.id)
    if profile is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "no food profile yet")
    return profile_out(profile)
