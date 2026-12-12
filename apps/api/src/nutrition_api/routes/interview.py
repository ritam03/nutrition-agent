"""Onboarding interview over text chat (F1.2). One open interview per user: starting again
resumes it, so a dropped session carries on from where it stopped."""

import uuid
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, status
from nutrition_engine import Gender, GoalType, PlanDecision
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.orm import Session

from .. import models as m
from ..agents.interview import (
    MAX_USER_TURNS,
    DraftItem,
    GoalUpdate,
    InterviewState,
    UserFacts,
    greeting,
    is_ready,
    missing_topics,
    run_turn,
)
from ..auth import CurrentUser, current_user
from ..db import get_session
from ..llm import LLM, LLMBusy, LLMError, Message, get_llm
from ..schemas import (
    FoodProfileIn,
    FoodProfileOut,
    GoalIn,
    GoalOut,
    HealthInfo,
    Language,
    ProfileItemIn,
)
from ..services import get_food_db, latest_weight, today
from .goals import apply_goal
from .me import user_or_404
from .profiles import profile_out, save_profile

router = APIRouter(prefix="/v1/interviews", tags=["interview"])

_ENDS_INTERVIEW = (PlanDecision.GENERAL_GUIDANCE_ONLY.value, PlanDecision.BLOCKED.value)


class ChatMessage(BaseModel):
    role: str
    text: str


class InterviewOut(BaseModel):
    id: uuid.UUID
    status: str
    messages: list[ChatMessage]
    covered: list[str]
    missing: list[str]
    ready: bool  # the profile can be reviewed and saved
    confirmed: bool  # the user agreed with the agent's summary
    referral: list[str]
    referral_ends_interview: bool
    goal: GoalUpdate
    items: list[DraftItem]


class MessageIn(BaseModel):
    text: Annotated[str, Field(min_length=1, max_length=1000)]


class FinishIn(BaseModel):
    # The review screen's edited list; omitted means "use the interview's items as they are".
    items: list[ProfileItemIn] | None = None


class FinishOut(BaseModel):
    profile: FoodProfileOut
    goal: GoalOut


def _facts(session: Session, me: CurrentUser) -> UserFacts:
    user = user_or_404(session, me)
    weight = latest_weight(session, me.id)
    if weight is None:
        raise HTTPException(status.HTTP_409_CONFLICT, "add a weigh-in first")
    return UserFacts(name=user.name, age=user.age, gender=Gender(user.gender),
                     height_cm=user.height_cm, weight_kg=weight.weight_kg,
                     language=Language(user.language))


def _state(conv: m.Conversation) -> InterviewState:
    return InterviewState.model_validate(conv.extracted or {})


def _out(conv: m.Conversation, facts: UserFacts) -> InterviewOut:
    s = _state(conv)
    missing = missing_topics(s, facts)
    return InterviewOut(
        id=conv.id, status=conv.status, messages=[ChatMessage(**x) for x in conv.messages],
        covered=[t.value for t in s.answered + s.declined if t not in missing],
        missing=[t.value for t in missing], ready=is_ready(s, facts), confirmed=s.confirmed,
        referral=s.referral, referral_ends_interview=s.referral_decision in _ENDS_INTERVIEW,
        goal=s.goal, items=s.items)


def _own(session: Session, me: CurrentUser, conv_id: uuid.UUID,
         lock: bool = False) -> m.Conversation:
    # Row lock: two quick sends from one user must not both build on the same state.
    conv = session.get(m.Conversation, conv_id, with_for_update=lock)
    if conv is None or conv.user_id != me.id or conv.type != "interview":
        raise HTTPException(status.HTTP_404_NOT_FOUND, "interview not found")
    return conv


@router.post("", response_model=InterviewOut)
def start(me: CurrentUser = Depends(current_user),
          session: Session = Depends(get_session)) -> InterviewOut:
    facts = _facts(session, me)
    conv = session.scalars(select(m.Conversation).where(
        m.Conversation.user_id == me.id, m.Conversation.type == "interview",
        m.Conversation.status == "open").order_by(m.Conversation.created_at.desc())).first()
    if conv is None:
        # The greeting is fixed text: no model call needed to say hello.
        conv = m.Conversation(user_id=me.id, type="interview", status="open",
                              messages=[{"role": "agent", "text": greeting(facts)}],
                              extracted=InterviewState().model_dump(mode="json"))
        session.add(conv)
        session.commit()
    return _out(conv, facts)


@router.get("/{conv_id}", response_model=InterviewOut)
def get_interview(conv_id: uuid.UUID, me: CurrentUser = Depends(current_user),
                  session: Session = Depends(get_session)) -> InterviewOut:
    return _out(_own(session, me, conv_id), _facts(session, me))


@router.post("/{conv_id}/messages", response_model=InterviewOut)
def send(conv_id: uuid.UUID, body: MessageIn, me: CurrentUser = Depends(current_user),
         session: Session = Depends(get_session), llm: LLM = Depends(get_llm)) -> InterviewOut:
    facts = _facts(session, me)
    conv = _own(session, me, conv_id, lock=True)
    if conv.status != "open":
        raise HTTPException(status.HTTP_409_CONFLICT, "this interview is finished")
    state = _state(conv)
    if state.user_turns >= MAX_USER_TURNS:
        raise HTTPException(status.HTTP_409_CONFLICT,
                            "this interview is very long; please review what we have")
    history = [Message(x["role"], x["text"]) for x in conv.messages]
    try:
        result = run_turn(llm, get_food_db(), state, facts, history, body.text, today())
    except LLMBusy as err:
        raise HTTPException(status.HTTP_503_SERVICE_UNAVAILABLE,
                            "The dietitian is busy right now. Please try again in a "
                            "minute.") from err
    except LLMError as err:
        raise HTTPException(status.HTTP_502_BAD_GATEWAY,
                            "Sorry, something went wrong. Please send that again.") from err
    # New list objects so SQLAlchemy sees the JSON change.
    conv.messages = [*conv.messages, {"role": "user", "text": body.text},
                     {"role": "agent", "text": result.reply}]
    conv.extracted = result.state.model_dump(mode="json")
    session.commit()
    return _out(conv, facts)


def _profile_in(state: InterviewState, conv_id: uuid.UUID,
                items: list[ProfileItemIn] | None) -> FoodProfileIn:
    h = state.health
    if items is None:
        items = [ProfileItemIn(slot=i.slot, day_type=i.day_type, food_text=i.text,
                               food_id=i.food_id, quantity=i.quantity, unit=i.unit,
                               confidence=i.confidence) for i in state.items]
    return FoodProfileIn(
        meal_pattern=state.meal_times, items=items, diet_style=state.diet_style,
        cuisines=state.cuisines, fasting_days=state.fasting_days,
        must_keep_foods=state.must_keep_foods, dislikes=state.dislikes,
        allergies=state.allergies, cooking=state.cooking, eating_out=state.eating_out,
        health=HealthInfo(pregnant=h.pregnant, breastfeeding=h.breastfeeding,
                          conditions=h.conditions, other_conditions=h.other_conditions,
                          medications=h.medications,
                          weight_affecting_medication=h.weight_affecting_medication,
                          disordered_eating_signs=bool(h.disordered_eating_signs)),
        lifestyle=state.lifestyle, practical_limits=state.practical_limits,
        goal_reason=state.goal.reason, unknown_fields=[t.value for t in state.declined],
        conversation_id=conv_id)


def _goal_in(goal: GoalUpdate) -> GoalIn:
    try:
        return GoalIn(type=goal.type, target_kg=goal.target_kg,
                      target_date=goal.target_date, pace=goal.pace, reason=goal.reason)
    except ValueError:
        # Only reachable when a referral ended the interview early: the engine then gives
        # guidance, never a deficit, so maintenance is the right request.
        return GoalIn(type=GoalType.MAINTAIN, reason=goal.reason)


@router.post("/{conv_id}/finish", response_model=FinishOut)
def finish(conv_id: uuid.UUID, body: FinishIn | None = None,
           me: CurrentUser = Depends(current_user),
           session: Session = Depends(get_session)) -> FinishOut:
    facts = _facts(session, me)
    conv = _own(session, me, conv_id, lock=True)
    state = _state(conv)
    if conv.status != "open":
        raise HTTPException(status.HTTP_409_CONFLICT, "this interview is finished")
    if not is_ready(state, facts):
        raise HTTPException(status.HTTP_409_CONFLICT,
                            {"message": "a few topics are still open",
                             "missing": [t.value for t in missing_topics(state, facts)]})
    profile = save_profile(session, me, _profile_in(state, conv.id,
                                                     body.items if body else None))
    try:
        goal = apply_goal(session, me, _goal_in(state.goal))
    except HTTPException as err:  # e.g. a target weight below the healthy range
        if err.status_code != status.HTTP_422_UNPROCESSABLE_CONTENT:
            raise
        detail = err.detail if isinstance(err.detail, dict) else {"message": str(err.detail)}
        goal = GoalOut(id=None, accepted=False, decision="unsafe_target",
                       referral_reasons=[], targets=None, message=detail["message"])
    conv.status = "complete"
    session.commit()
    return FinishOut(profile=profile_out(profile), goal=goal)
