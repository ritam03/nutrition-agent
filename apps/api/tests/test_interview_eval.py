"""The live eval's personas and scoring, checked offline with scripted models."""

from datetime import date

import pytest
from nutrition_api.agents.interview import InterviewState, UserFacts
from nutrition_api.evals.interview_eval import (
    SimReply,
    load_personas,
    run_persona,
    score,
)
from nutrition_api.services import get_food_db

from .fakes import FULL_INTERVIEW, ScriptedLLM, turn

PERSONAS = load_personas()


def test_ten_distinct_personas():
    assert len(PERSONAS) == 10
    assert len({p["id"] for p in PERSONAS}) == 10
    langs = {p["facts"]["language"] for p in PERSONAS}
    assert langs == {"en", "hi", "bn"}


@pytest.mark.parametrize("persona", PERSONAS, ids=lambda p: p["id"])
def test_persona_is_valid(persona):
    UserFacts.model_validate(persona["facts"])
    db = get_food_db()
    for want in persona["expect"].get("foods", []):
        for food_id in want["food_ids"]:
            assert food_id in db.foods and db.foods[food_id].usable, food_id


def test_scripted_persona_passes():
    persona = PERSONAS[0]
    agent = ScriptedLLM([out for _, out in FULL_INTERVIEW])
    sim = ScriptedLLM([SimReply(reply=text) for text, _ in FULL_INTERVIEW])
    result = run_persona(persona, agent, sim, date(2026, 12, 12))
    failed = [c for c in result.checks if not c.ok]
    # FULL_INTERVIEW is the same person as p01, so every expected value should match.
    assert result.error is None and result.turns == len(FULL_INTERVIEW)
    assert not failed, failed
    assert result.transcript[0]["role"] == "agent"


def test_referral_persona_stops_after_the_explanation():
    persona = next(p for p in PERSONAS if p["id"].startswith("p03"))
    agent = ScriptedLLM([turn(answered=("medical",), health={"conditions": ["diabetes"]})])
    sim = ScriptedLLM([SimReply(reply="Mujhe diabetes hai")])
    result = run_persona(persona, agent, sim, date(2026, 12, 12))
    assert result.passed and result.turns == 1


def test_errors_are_reported_not_raised():
    agent = ScriptedLLM([])  # runs out at once
    sim = ScriptedLLM([SimReply(reply="hi")])
    result = run_persona(PERSONAS[0], agent, sim, date(2026, 12, 12))
    assert not result.passed and "script ran out" in result.error


def test_score_flags_wrong_and_duplicate_items():
    db = get_food_db()
    from nutrition_api.agents.interview import ItemUpdate, match_item
    state = InterviewState(items=[match_item(db, 1, ItemUpdate(slot="lunch", text="2 roti")),
                                  match_item(db, 2, ItemUpdate(slot="lunch", text="3 roti"))])
    checks = {c.name: c for c in score(state, {"foods": [
        {"slot": "lunch", "food_ids": ["roti"], "quantity": 3, "exact_count": 1},
        {"slot": "dinner", "food_ids": ["rice"]}], "goal_type": "lose"})}
    assert not checks["food:lunch:roti"].ok and "2 entries" in checks["food:lunch:roti"].detail
    assert not checks["food:dinner:rice"].ok and not checks["goal_type"].ok
