"""F1.1 basic form, weigh-ins, and the DPDP rights to export and delete all data."""

from datetime import UTC, datetime

from fastapi import APIRouter, Depends, HTTPException, Response, status
from nutrition_engine import trend_weights
from nutrition_engine.constants import MAX_AGE, MIN_AGE
from sqlalchemy import delete, select
from sqlalchemy.orm import Session

from .. import models as m
from ..auth import CurrentUser, current_user
from ..db import get_session
from ..schemas import UserIn, UserOut, WeighInIn, WeighInOut
from ..services import latest_weight, today

router = APIRouter(prefix="/v1", tags=["me"])


def user_or_404(session: Session, me: CurrentUser) -> m.User:
    user = session.get(m.User, me.id)
    if user is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "complete the sign-up form first")
    return user


def _user_out(session: Session, user: m.User) -> UserOut:
    w = latest_weight(session, user.id)
    out = UserOut.model_validate(user)
    out.latest_weight_kg = w.weight_kg if w else None
    return out


@router.put("/me", response_model=UserOut)
def upsert_me(body: UserIn, me: CurrentUser = Depends(current_user),
              session: Session = Depends(get_session)) -> UserOut:
    # Minors are blocked before anything is stored.
    if body.age < MIN_AGE:
        raise HTTPException(status.HTTP_403_FORBIDDEN,
                            "This app is for adults 18 and over. Please talk to a doctor or "
                            "a registered dietitian for advice that suits you.")
    if body.age > MAX_AGE:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT,
                            f"Age must be {MIN_AGE} to {MAX_AGE}.")
    now = datetime.now(UTC)
    user = session.get(m.User, me.id)
    if user is None:
        user = m.User(id=me.id, consent_terms_at=now, consent_disclaimer_at=now)
        session.add(user)
    user.name, user.age, user.gender = body.name, body.age, body.gender.value
    user.height_cm, user.language = body.height_cm, body.language.value
    user.keep_audio = body.keep_audio and body.consent_voice
    if body.consent_voice and user.consent_voice_at is None:
        user.consent_voice_at = now
    if not body.consent_voice:
        user.consent_voice_at = None
    session.flush()
    _upsert_weigh_in(session, user, WeighInIn(date=today(), weight_kg=body.weight_kg,
                                              waist_cm=body.waist_cm))
    session.commit()
    return _user_out(session, user)


@router.get("/me", response_model=UserOut)
def get_me(me: CurrentUser = Depends(current_user),
           session: Session = Depends(get_session)) -> UserOut:
    return _user_out(session, user_or_404(session, me))


@router.delete("/me", status_code=status.HTTP_204_NO_CONTENT)
def delete_me(me: CurrentUser = Depends(current_user),
              session: Session = Depends(get_session)) -> Response:
    """Deletes every row we hold for this user (all tables cascade from users)."""
    session.execute(delete(m.User).where(m.User.id == me.id))
    session.commit()
    return Response(status_code=status.HTTP_204_NO_CONTENT)


_EXPORT_TABLES = [m.Goal, m.FoodProfile, m.Plan, m.MealLog, m.WeighIn, m.Conversation,
                  m.Alert, m.Referral, m.UserFood]


def _row(obj: object) -> dict:
    out = {}
    for col in obj.__table__.columns:  # type: ignore[attr-defined]
        value = getattr(obj, col.key)
        out[col.key] = value.isoformat() if hasattr(value, "isoformat") else (
            str(value) if col.key.endswith("id") and value is not None else value)
    return out


@router.get("/me/export")
def export_me(me: CurrentUser = Depends(current_user),
              session: Session = Depends(get_session)) -> dict:
    user = user_or_404(session, me)
    data: dict = {"user": _row(user)}
    for table in _EXPORT_TABLES:
        rows = session.scalars(select(table).where(table.user_id == me.id)).all()
        items = []
        for row in rows:
            item = _row(row)
            if hasattr(row, "items"):
                item["items"] = [_row(i) for i in row.items]
            items.append(item)
        data[table.__tablename__] = items
    return data


# --- Weigh-ins ---------------------------------------------------------------------------

def _upsert_weigh_in(session: Session, user: m.User, body: WeighInIn) -> None:
    row = session.scalars(select(m.WeighIn).where(m.WeighIn.user_id == user.id,
                                                  m.WeighIn.date == body.date)).first()
    if row is None:
        session.add(m.WeighIn(user_id=user.id, date=body.date, weight_kg=body.weight_kg,
                              waist_cm=body.waist_cm))
    else:
        row.weight_kg = body.weight_kg
        row.waist_cm = body.waist_cm if body.waist_cm is not None else row.waist_cm
    session.flush()
    _recompute_trend(session, user)


def _recompute_trend(session: Session, user: m.User) -> None:
    """E7: trend weight is recomputed over all weigh-ins, so back-dated entries are fine."""
    rows = session.scalars(select(m.WeighIn).where(m.WeighIn.user_id == user.id)
                           .order_by(m.WeighIn.date)).all()
    for row, point in zip(rows, trend_weights([(r.date, r.weight_kg) for r in rows]),
                          strict=True):
        row.trend_kg = round(point.trend_kg, 2)


@router.post("/weigh-ins", response_model=list[WeighInOut])
def add_weigh_in(body: WeighInIn, me: CurrentUser = Depends(current_user),
                 session: Session = Depends(get_session)) -> list[m.WeighIn]:
    user = user_or_404(session, me)
    if body.date > today():
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, "date is in the future")
    _upsert_weigh_in(session, user, body)
    session.commit()
    return list_weigh_ins(me, session)


@router.get("/weigh-ins", response_model=list[WeighInOut])
def list_weigh_ins(me: CurrentUser = Depends(current_user),
                   session: Session = Depends(get_session)) -> list[m.WeighIn]:
    return list(session.scalars(select(m.WeighIn).where(m.WeighIn.user_id == me.id)
                                .order_by(m.WeighIn.date)).all())
