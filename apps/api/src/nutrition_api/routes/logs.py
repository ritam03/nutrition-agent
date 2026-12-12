"""F3 quick logging (text or explicit items), day summary, and the 7-day edit window."""

import uuid
from datetime import date, timedelta

from fastapi import APIRouter, Depends, HTTPException, Response, status
from nutrition_engine import Nutrients, total_nutrients
from nutrition_fooddb import ItemStatus, estimate_meal
from sqlalchemy import select
from sqlalchemy.orm import Session

from .. import models as m
from ..auth import CurrentUser, current_user
from ..db import get_session
from ..schemas import DaySummary, LogIn, LogItemOut, LogOut, Slot, Unresolved
from ..services import food_or_404, get_food_db, nutrients_out, portion, today
from ..settings import settings
from .me import user_or_404

router = APIRouter(prefix="/v1", tags=["logs"])


def _item_row(food_id: str, food_name: str, quantity: float, unit: str, grams: float,
              n: Nutrients) -> m.LogItem:
    return m.LogItem(food_id=food_id, food_name=food_name, quantity=quantity, unit=unit,
                     grams=grams, kcal=n.kcal, protein_g=n.protein_g, carbs_g=n.carbs_g,
                     fat_g=n.fat_g, fibre_g=n.fibre_g, sugar_g=n.sugar_g,
                     sodium_mg=n.sodium_mg)


def _row_nutrients(i: m.LogItem) -> Nutrients:
    return Nutrients(i.kcal, i.protein_g, i.carbs_g, i.fat_g, i.fibre_g, i.sugar_g,
                     i.sodium_mg)


def _check_window(day: date) -> None:
    now = today()
    if day > now:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, "date is in the future")
    if day < now - timedelta(days=settings.log_edit_window_days):
        raise HTTPException(status.HTTP_403_FORBIDDEN,
                            f"logs older than {settings.log_edit_window_days} days are locked")


def _target_kcal(session: Session, user_id: uuid.UUID) -> tuple[int | None, int | None]:
    plan = session.scalars(select(m.Plan).where(m.Plan.user_id == user_id,
                                                m.Plan.status == "active")).first()
    targets = plan.targets if plan else None
    if targets is None:
        goal = session.scalars(select(m.Goal).where(m.Goal.user_id == user_id,
                                                    m.Goal.status == "active")).first()
        targets = goal.targets if goal else None
    if not targets:
        return None, None
    return targets.get("kcal_per_day"), targets.get("protein_g")


def _day_logs(session: Session, user_id: uuid.UUID, day: date) -> list[m.MealLog]:
    return list(session.scalars(select(m.MealLog).where(m.MealLog.user_id == user_id,
                                                        m.MealLog.date == day)
                                .order_by(m.MealLog.created_at)).all())


def _log_out(session: Session, log: m.MealLog,
             unresolved: list[Unresolved] | None = None) -> LogOut:
    day_total = total_nutrients(_row_nutrients(i) for lg in _day_logs(session, log.user_id,
                                                                       log.date)
                                for i in lg.items)
    target, _ = _target_kcal(session, log.user_id)
    return LogOut(
        id=log.id, date=log.date, slot=Slot(log.slot), source=log.source, status=log.status,
        items=[LogItemOut.model_validate(i) for i in log.items],
        total=nutrients_out(total_nutrients(_row_nutrients(i) for i in log.items)),
        unresolved=unresolved or [], day_kcal=round(day_total.kcal),
        day_kcal_left=round(target - day_total.kcal) if target is not None else None)


def _build_items(body: LogIn) -> tuple[list[m.LogItem], list[Unresolved]]:
    db = get_food_db()
    rows: list[m.LogItem] = []
    for item in body.items:
        food = food_or_404(db, item.food_id)
        unit, grams, n = portion(db, food, item.quantity, item.unit)
        rows.append(_item_row(food.id, food.name, item.quantity, unit, grams, n))
    unresolved: list[Unresolved] = []
    if body.text:
        for r in estimate_meal(db, body.text).items:
            if r.status is ItemStatus.OK:
                assert r.food and r.unit and r.grams is not None and r.nutrients
                rows.append(_item_row(r.food.id, r.food.name, r.parsed.quantity, r.unit,
                                      r.grams, r.nutrients))
            else:
                unresolved.append(Unresolved(text=r.parsed.raw, reason=r.status.value,
                                             candidates=[h.food.id for h in r.candidates]))
    return rows, unresolved


@router.post("/logs", response_model=LogOut, status_code=status.HTTP_201_CREATED)
def create_log(body: LogIn, me: CurrentUser = Depends(current_user),
               session: Session = Depends(get_session)) -> LogOut:
    user_or_404(session, me)
    _check_window(body.date)
    rows, unresolved = _build_items(body)
    if not rows:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT,
                            {"message": "no food recognised",
                             "unresolved": [u.model_dump() for u in unresolved]})
    log = m.MealLog(user_id=me.id, date=body.date, slot=body.slot.value, source=body.source,
                    status="partial" if unresolved else "logged", raw_text=body.text,
                    notes=body.notes, items=rows)
    session.add(log)
    session.commit()
    return _log_out(session, log, unresolved)


def _owned_log(session: Session, me: CurrentUser, log_id: uuid.UUID) -> m.MealLog:
    log = session.get(m.MealLog, log_id)
    if log is None or log.user_id != me.id:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "log not found")
    return log


@router.put("/logs/{log_id}", response_model=LogOut)
def replace_log(log_id: uuid.UUID, body: LogIn, me: CurrentUser = Depends(current_user),
                session: Session = Depends(get_session)) -> LogOut:
    log = _owned_log(session, me, log_id)
    _check_window(log.date)
    _check_window(body.date)
    rows, unresolved = _build_items(body)
    if not rows:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, "no food recognised")
    log.date, log.slot, log.source = body.date, body.slot.value, body.source
    log.raw_text, log.notes = body.text, body.notes
    log.status = "partial" if unresolved else "logged"
    log.items = rows
    session.commit()
    return _log_out(session, log, unresolved)


@router.delete("/logs/{log_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_log(log_id: uuid.UUID, me: CurrentUser = Depends(current_user),
               session: Session = Depends(get_session)) -> Response:
    log = _owned_log(session, me, log_id)
    _check_window(log.date)
    session.delete(log)
    session.commit()
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.get("/days/{day}", response_model=DaySummary)
def day_summary(day: date, me: CurrentUser = Depends(current_user),
                session: Session = Depends(get_session)) -> DaySummary:
    logs = _day_logs(session, me.id, day)
    total = total_nutrients(_row_nutrients(i) for lg in logs for i in lg.items)
    target_kcal, target_protein = _target_kcal(session, me.id)
    status_ = "empty" if not logs else (
        "partial" if any(lg.status == "partial" for lg in logs) else "logged")
    return DaySummary(date=day, status=status_, total=nutrients_out(total),
                      target_kcal=target_kcal, target_protein_g=target_protein,
                      logs=[_log_out(session, lg) for lg in logs])
