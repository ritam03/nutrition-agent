"""Interview agent logic without the database: merging, completion rule, safety, guards."""

from datetime import date

import pytest
from nutrition_api.agents.interview import (
    REQUIRED,
    InterviewState,
    ItemUpdate,
    Topic,
    UserFacts,
    apply_update,
    build_prompt,
    greeting,
    has_number_claim,
    is_ready,
    match_item,
    missing_topics,
    run_turn,
    screening,
    strip_number_claims,
)
from nutrition_api.llm import Message, inline_schema
from nutrition_api.schemas import Language
from nutrition_api.services import get_food_db
from nutrition_engine import Gender, PlanDecision

from .fakes import FULL_INTERVIEW, ScriptedLLM, turn

TODAY = date(2026, 12, 12)
MAN = UserFacts(name="Ravi Kumar", age=30, gender=Gender.MALE, height_cm=182, weight_kg=90,
                language=Language.EN)
WOMAN = MAN.model_copy(update={"name": "Priya", "gender": Gender.FEMALE, "weight_kg": 70,
                               "height_cm": 160})


@pytest.fixture(scope="module")
def db():
    return get_food_db()


def play(db, facts: UserFacts, script) -> InterviewState:
    llm = ScriptedLLM([out for _, out in script])
    state, history = InterviewState(), [Message("agent", greeting(facts))]
    for text, _ in script:
        result = run_turn(llm, db, state, facts, history, text, TODAY)
        state = result.state
        history += [Message("user", text), Message("agent", result.reply)]
    return state


def test_full_interview_builds_a_complete_profile(db):
    state = play(db, MAN, FULL_INTERVIEW)
    assert missing_topics(state, MAN) == []
    assert is_ready(state, MAN) and state.summary_shown and state.confirmed
    roti = next(i for i in state.items if i.text == "3 roti")
    assert roti.status == "ok" and roti.food_id and roti.quantity == 3 and roti.grams > 0
    assert state.goal.target_kg == 80 and state.lifestyle.activity == "light"
    assert state.must_keep_foods == ["fish"] and state.referral_decision is None


def test_match_item_statuses(db):
    ok = match_item(db, 1, ItemUpdate(slot="lunch", text="2 roti"))
    assert ok.status == "ok" and ok.quantity == 2 and ok.grams == pytest.approx(
        2 * match_item(db, 2, ItemUpdate(slot="lunch", text="1 roti")).grams)
    unknown = match_item(db, 3, ItemUpdate(slot="lunch", text="1 plate zzqx blorp"))
    assert unknown.status == "unknown_food" and unknown.food_id is None
    no_amount = match_item(db, 4, ItemUpdate(slot="dinner", text="paneer"))
    assert no_amount.food_id == "paneer" and no_amount.status == "needs_unit"
    assumed = match_item(db, 5, ItemUpdate(slot="lunch", text="roti"))
    assert assumed.status == "ok" and assumed.confidence <= 0.5


def test_merge_keeps_old_facts_and_grows_lists(db):
    s = apply_update(InterviewState(), turn(cooking={"oil_type": "mustard"},
                                            dislikes=["karela"]), db)
    s = apply_update(s, turn(cooking={"who_cooks": "self"}, dislikes=["Karela", "lauki"]), db)
    assert s.cooking.oil_type == "mustard" and s.cooking.who_cooks == "self"
    assert s.dislikes == ["karela", "lauki"]
    s = apply_update(s, turn(health={"conditions": ["thyroid"]}), db)
    s = apply_update(s, turn(health={"conditions": ["thyroid", "diabetes"]}), db)
    assert s.health.conditions == ["thyroid", "diabetes"]


def test_corrections_replace_items_and_meal_times(db):
    s = apply_update(InterviewState(), turn(add_items=[{"slot": "lunch", "text": "2 roti"}],
                                            meal_times=[{"slot": "lunch", "time": "13:00"}]),
                     db)
    s = apply_update(s, turn(remove_item_ids=[1], add_items=[{"slot": "lunch",
                                                              "text": "4 roti"}],
                             meal_times=[{"slot": "lunch", "time": "14:00"}]), db)
    assert [i.text for i in s.items] == ["4 roti"] and s.items[0].id == 2
    assert [t.time for t in s.meal_times] == ["14:00"]


def test_required_topics_cannot_be_declined(db):
    s = apply_update(InterviewState(), turn(declined=("medical", "goal", "eating_out")), db)
    assert s.declined == [Topic.EATING_OUT]
    assert REQUIRED <= set(missing_topics(s, MAN))


def test_answered_is_not_enough_without_the_data(db):
    s = apply_update(InterviewState(), turn(answered=("goal", "typical_day", "medical"),
                                            goal={"type": "lose", "target_kg": 80}), db)
    missing = missing_topics(s, WOMAN)
    # lose needs a date or pace; a usual day needs items; women are asked about pregnancy
    assert {Topic.GOAL, Topic.TYPICAL_DAY, Topic.MEDICAL} <= set(missing)
    s = apply_update(s, turn(goal={"pace": "slow"}, add_items=[{"slot": "lunch",
                                                                 "text": "2 roti"}],
                             health={"pregnant": False, "breastfeeding": False}), db)
    assert not {Topic.GOAL, Topic.TYPICAL_DAY, Topic.MEDICAL} & set(missing_topics(s, WOMAN))
    s = apply_update(s, turn(health={"medications": ["metformin"]}), db)
    assert Topic.MEDICAL in missing_topics(s, WOMAN)  # medicine named, effect not yet known


def test_medical_referral_ends_the_interview_early(db):
    llm = ScriptedLLM([turn(answered=("medical",), health={"conditions": ["diabetes"]})])
    result = run_turn(llm, db, InterviewState(), MAN, [], "I have diabetes", TODAY)
    assert result.state.referral == ["medical_condition"]
    assert result.state.referral_decision == PlanDecision.GENERAL_GUIDANCE_ONLY
    assert is_ready(result.state, MAN)
    assert "doctor" in build_prompt(result.state, MAN, TODAY)


def test_high_bmi_is_no_deficit_but_interview_continues(db):
    heavy = MAN.model_copy(update={"weight_kg": 125})
    decision, reasons = screening(InterviewState(), heavy)
    assert decision is PlanDecision.NO_DEFICIT and reasons == ["high_bmi"]
    s = InterviewState(referral_decision=decision.value)
    assert not is_ready(s, heavy) and "Do not promise weight loss" in build_prompt(s, heavy,
                                                                                   TODAY)


@pytest.mark.parametrize("text", ["That's about 1800 kcal a day.", "Aim for 60 g of protein.",
                                  "Roughly 2,000 calories!", "Have 25 grams fibre daily."])
def test_number_claims_are_caught(text):
    assert has_number_claim(text)


@pytest.mark.parametrize("text", ["How many rotis, 2 or 3?", "Do you take 2 cups of chai?",
                                  "Lunch at 1:30 pm?", "100 g paneer, right?"])
def test_ordinary_numbers_are_fine(text):
    assert not has_number_claim(text)


def test_number_guard_retries_then_strips(db):
    llm = ScriptedLLM([turn(reply="You need 1800 kcal. What do you eat?"),
                       turn(reply="Your target is 1800 kcal. What do you eat for lunch?")])
    result = run_turn(llm, db, InterviewState(), MAN, [], "hi", TODAY)
    assert result.reply == "What do you eat for lunch?"
    assert "nutrient numbers" in llm.calls[1][0]
    assert strip_number_claims("1800 kcal.") == "Thanks! Let's keep going."


def test_prompt_asks_for_recap_and_clarifications(db):
    s = apply_update(InterviewState(), turn(answered=("goal", "meal_pattern", "beverages"),
                                            add_items=[{"slot": "lunch",
                                                        "text": "1 plate zzqx blorp"}]), db)
    prompt = build_prompt(s, MAN, TODAY)
    assert "one-line recap" in prompt and "[1] 1 plate zzqx blorp" in prompt
    llm = ScriptedLLM([turn(reply="So far: ... What is zzqx?")])
    s2 = run_turn(llm, db, s, MAN, [], "ok", TODAY).state
    assert s2.topics_since_recap == 0 and s2.items[0].clarify_asked
    assert "Ask briefly about these" not in build_prompt(s2, MAN, TODAY)


def test_history_is_trimmed(db):
    history = [Message("user", f"m{i}") for i in range(100)]
    llm = ScriptedLLM([turn()])
    run_turn(llm, db, InterviewState(), MAN, history, "latest", TODAY)
    sent = llm.calls[0][1]
    assert len(sent) == 31 and sent[-1].text == "latest" and sent[0].text == "m70"


def test_summary_needs_readiness(db):
    llm = ScriptedLLM([turn(summary_given=True, summary_confirmed=True)])
    s = run_turn(llm, db, InterviewState(), MAN, [], "yes", TODAY).state
    assert not s.summary_shown and not s.confirmed


def test_greeting_in_each_language():
    for lang in Language:
        assert "Ravi" in greeting(MAN.model_copy(update={"language": lang}))


def test_llm_schema_is_self_contained():
    from nutrition_api.agents.interview import TurnOutput
    assert "$ref" not in str(inline_schema(TurnOutput))
    assert "$defs" not in inline_schema(TurnOutput)
