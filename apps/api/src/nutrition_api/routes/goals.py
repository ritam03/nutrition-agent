"""Goals go through the engine: safety screening first, then targets (E2: unsafe goals get a
later date, never a deeper deficit). Referral reasons are recorded."""

from datetime import timedelta

from fastapi import APIRouter, Depends, HTTPException, status
from nutrition_engine import FORMULA_VERSION, PlanDecision, UnsafeTargetWeight, compute_targets
from sqlalchemy import select, update
from sqlalchemy.orm import Session

from .. import models as m
from ..auth import CurrentUser, current_user
from ..db import get_session
from ..schemas import GoalIn, GoalOut
from ..services import (
    engine_goal,
    health_for,
    latest_profile,
    latest_weight,
    person_for,
    to_jsonable,
    today,
)
from .me import user_or_404

router = APIRouter(prefix="/v1", tags=["goals"])

_MESSAGES = {
    PlanDecision.BLOCKED: "This app is for adults 18 to 80.",
    PlanDecision.GENERAL_GUIDANCE_ONLY: (
        "Because of your health details, a calorie plan isn't right without your doctor. "
        "We'll share general healthy-eating guidance; please see a doctor or a registered "
        "dietitian for a personal plan."),
    PlanDecision.NO_DEFICIT: (
        "A weight-loss plan isn't safe to start without a doctor's check. We can help you "
        "keep your weight steady meanwhile."),
}


def _record_referrals(session: Session, me: CurrentUser, reasons: list[str]) -> None:
    existing = set(session.scalars(select(m.Referral.reason)
                                   .where(m.Referral.user_id == me.id)).all())
    for reason in reasons:
        if reason not in existing:
            session.add(m.Referral(user_id=me.id, reason=reason))


@router.post("/goals", response_model=GoalOut)
def set_goal(body: GoalIn, me: CurrentUser = Depends(current_user),
             session: Session = Depends(get_session)) -> GoalOut:
    return apply_goal(session, me, body)


def apply_goal(session: Session, me: CurrentUser, body: GoalIn) -> GoalOut:
    """Run a goal through the engine and store it (also used when an interview finishes)."""
    user = user_or_404(session, me)
    weight = latest_weight(session, me.id)
    if weight is None:
        raise HTTPException(status.HTTP_409_CONFLICT, "add a weigh-in first")
    profile = latest_profile(session, me.id)
    on = today()
    try:
        result = compute_targets(person_for(user, weight.weight_kg, profile),
                                 engine_goal(body, on), health_for(profile))
    except UnsafeTargetWeight as err:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT,
                            {"message": str(err), "limit_kg": round(err.limit_kg, 1)}) from err
    except ValueError as err:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, str(err)) from err

    s = result.screening
    reasons = [r.value for r in s.reasons]
    _record_referrals(session, me, reasons)
    if result.targets is None:
        session.commit()
        return GoalOut(id=None, accepted=False, decision=s.decision.value,
                       referral_reasons=reasons, targets=None,
                       message=_MESSAGES.get(s.decision, "This goal isn't available."))

    t = result.targets
    targets = to_jsonable(t)
    session.execute(update(m.Goal).where(m.Goal.user_id == me.id, m.Goal.status == "active")
                    .values(status="replaced"))
    goal = m.Goal(user_id=me.id, type=body.type.value, target_kg=body.target_kg,
                  target_date=body.target_date, pace=body.pace.value if body.pace else None,
                  reason=body.reason, targets=targets, engine_version=FORMULA_VERSION)
    session.add(goal)
    session.commit()

    suggested = on + timedelta(days=t.deadline_days) if t.deadline_extended and \
        t.deadline_days else None
    if not t.goal_achievable:
        message = t.warnings[0]
    elif suggested:
        message = (f"Reaching that by your date would need an unsafe pace, so we suggest "
                   f"{suggested.isoformat()} instead.")
    else:
        message = "Goal set."
    return GoalOut(id=goal.id, accepted=True, decision=s.decision.value,
                   referral_reasons=reasons, targets=targets,
                   suggested_target_date=suggested, message=message)


@router.get("/goals/active", response_model=GoalOut)
def active_goal(me: CurrentUser = Depends(current_user),
                session: Session = Depends(get_session)) -> GoalOut:
    goal = session.scalars(select(m.Goal).where(m.Goal.user_id == me.id,
                                                m.Goal.status == "active")).first()
    if goal is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "no active goal")
    reasons = list(session.scalars(select(m.Referral.reason)
                                   .where(m.Referral.user_id == me.id)).all())
    return GoalOut(id=goal.id, accepted=True, decision="active", referral_reasons=reasons,
                   targets=goal.targets, message="Active goal.")
