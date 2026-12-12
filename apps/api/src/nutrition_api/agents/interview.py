"""Onboarding interview agent (PRD F1.2), text chat first; M7 puts voice on top of it.

One LLM call per user message (the Gemini free tier allows only a few hundred calls a
day). The call returns the reply to show and the facts the user just gave (`TurnOutput`).
Code does everything that must be reliable:
- matches foods to the database and turns portions into grams (never the LLM),
- decides which topics are still missing (the completion rule),
- runs the engine's safety screen after each turn and steers to a kind referral,
- stops calorie or nutrient numbers from reaching the user.
"""

import re
from datetime import date
from enum import StrEnum
from typing import Annotated, Literal, TypeVar

from nutrition_engine import (
    ActivityLevel,
    Condition,
    Gender,
    GoalType,
    HealthScreen,
    Pace,
    Person,
    PlanDecision,
    screen,
)
from nutrition_fooddb import FoodDatabase
from nutrition_fooddb.calculator import ItemStatus, resolve_item
from nutrition_fooddb.parse import parse_item
from pydantic import BaseModel, Field

from ..llm import LLM, Message
from ..schemas import (
    Cooking,
    DayType,
    DietStyle,
    EatingOut,
    Language,
    Lifestyle,
    MealTime,
    Slot,
)

MAX_USER_TURNS = 80
HISTORY_MESSAGES = 30  # older turns live on in the extracted state, not the prompt
RECAP_EVERY = 3  # topics between one-line recaps (PRD: every 3 to 4 topics)


class Topic(StrEnum):
    GOAL = "goal"
    MEAL_PATTERN = "meal_pattern"
    TYPICAL_DAY = "typical_day"
    BEVERAGES = "beverages"
    COOKING = "cooking"
    EATING_OUT = "eating_out"
    FOOD_STYLE = "food_style"
    ALLERGIES = "allergies"
    MEDICAL = "medical"
    LIFESTYLE = "lifestyle"
    PRACTICAL_LIMITS = "practical_limits"


# Safety needs these answered; the user cannot skip them.
REQUIRED = frozenset({Topic.GOAL, Topic.TYPICAL_DAY, Topic.MEDICAL})

TOPIC_GUIDE = {
    Topic.GOAL: "lose, gain or maintain; target weight in kg; target date or preferred pace "
                "(slow, moderate, fast); the reason (wedding, health, fitness)",
    Topic.MEAL_PATTERN: "how many times a day they eat and at what times",
    Topic.TYPICAL_DAY: "a usual day meal by meal (early morning, breakfast, mid-morning, "
                       "lunch, evening snack, dinner, late night): each item and how much "
                       "(katori, roti count, glass, piece, plate)",
    Topic.BEVERAGES: "tea or coffee (cups, sugar, milk), juices, soft drinks, alcohol",
    Topic.COOKING: "who cooks, the oil used and roughly how much, how often fried food",
    Topic.EATING_OUT: "how often they eat out or order in, and what they usually order",
    Topic.FOOD_STYLE: "veg / eggetarian / non-veg / Jain / vegan; regional cuisine; fasting "
                      "days; foods they love and won't give up; dislikes",
    Topic.ALLERGIES: "food allergies or intolerances",
    Topic.MEDICAL: "any diagnosed condition (diabetes, heart, kidney, liver, thyroid, other), "
                   "regular medicines (names only), and for women: pregnant or breastfeeding",
    Topic.LIFESTYLE: "job type, exercise (type, days a week), daily steps if known, sleep "
                     "hours, stress",
    Topic.PRACTICAL_LIMITS: "food budget, time to cook, hostel or PG food, travel",
}


# --- What the LLM returns each turn ------------------------------------------------------

class GoalUpdate(BaseModel):
    type: GoalType | None = None
    target_kg: Annotated[float | None, Field(ge=30, le=250)] = None
    target_date: date | None = None
    pace: Pace | None = None
    reason: Annotated[str | None, Field(max_length=200)] = None


class ItemUpdate(BaseModel):
    slot: Slot
    day_type: DayType = DayType.ALL
    text: Annotated[str, Field(min_length=1, max_length=120,
                               description="quantity, unit and food in simple English or "
                                           "transliteration, e.g. '2 roti', '1 katori dal'")]


class HealthUpdate(BaseModel):
    pregnant: bool | None = None
    breastfeeding: bool | None = None
    conditions: list[Condition] = []
    other_conditions: list[str] = []
    medications: list[str] = []
    weight_affecting_medication: bool | None = None
    disordered_eating_signs: bool | None = None


class ProfileUpdate(BaseModel):
    goal: GoalUpdate | None = None
    meal_times: list[MealTime] = []
    add_items: list[ItemUpdate] = []
    remove_item_ids: list[int] = []  # corrections: remove, then add the right item
    diet_style: DietStyle | None = None
    cuisines: list[str] = []
    fasting_days: list[str] = []
    must_keep_foods: list[str] = []
    dislikes: list[str] = []
    allergies: list[str] = []
    cooking: Cooking | None = None
    eating_out: EatingOut | None = None
    health: HealthUpdate | None = None
    lifestyle: Lifestyle | None = None
    practical_limits: Annotated[str | None, Field(max_length=300)] = None


class TurnOutput(BaseModel):
    reply: Annotated[str, Field(min_length=1, max_length=1500)]
    update: ProfileUpdate = ProfileUpdate()
    topics_answered: list[Topic] = []
    topics_declined: list[Topic] = []
    summary_given: bool = False  # this reply is the end-of-interview summary
    summary_confirmed: bool = False  # the user said the summary is right


# --- Interview state (stored on the conversation) ----------------------------------------

class DraftItem(BaseModel):
    id: int
    slot: Slot
    day_type: DayType
    text: str
    status: Literal["ok", "unknown_food", "needs_unit"]
    food_id: str | None = None
    food_name: str | None = None
    quantity: float | None = None
    unit: str | None = None
    grams: float | None = None
    confidence: float = 0.0
    clarify_asked: bool = False


class InterviewState(BaseModel):
    goal: GoalUpdate = GoalUpdate()
    items: list[DraftItem] = []
    next_item_id: int = 1
    meal_times: list[MealTime] = []
    diet_style: DietStyle | None = None
    cuisines: list[str] = []
    fasting_days: list[str] = []
    must_keep_foods: list[str] = []
    dislikes: list[str] = []
    allergies: list[str] = []
    cooking: Cooking = Cooking()
    eating_out: EatingOut = EatingOut()
    health: HealthUpdate = HealthUpdate()
    lifestyle: Lifestyle = Lifestyle()
    practical_limits: str | None = None
    answered: list[Topic] = []
    declined: list[Topic] = []
    topics_since_recap: int = 0
    referral: list[str] = []  # engine referral reasons found so far
    referral_decision: str | None = None
    summary_shown: bool = False
    confirmed: bool = False
    user_turns: int = 0


class UserFacts(BaseModel):
    """What the form already told us (never asked again)."""

    name: str
    age: int
    gender: Gender
    height_cm: float
    weight_kg: float
    language: Language


M = TypeVar("M", bound=BaseModel)


# --- Merging -----------------------------------------------------------------------------

def _union(old: list[str], new: list[str]) -> list[str]:
    seen = {s.casefold() for s in old}
    return old + [s for s in new if s.strip() and s.casefold() not in seen]


def _merge_model(old: M, new: BaseModel | None) -> M:
    """Fields the user just gave replace old ones; lists grow; unset (None) fields keep."""
    if new is None:
        return old
    data = old.model_dump()
    for key, value in new.model_dump().items():
        if key not in data:
            continue
        if isinstance(value, list):
            data[key] = _union(data[key], value) if value and isinstance(value[0], str) \
                else list(dict.fromkeys([*data[key], *value]))
        elif value is not None:
            data[key] = value
    return type(old).model_validate(data)


def match_item(db: FoodDatabase, item_id: int, update: ItemUpdate) -> DraftItem:
    """The meal-text parser and food search turn '2 roti' into a food and grams."""
    base = DraftItem(id=item_id, slot=update.slot, day_type=update.day_type,
                     text=update.text, status="unknown_food")
    parsed = parse_item(update.text)
    if parsed is None:
        return base
    r = resolve_item(db, parsed)
    if r.food is None:
        return base
    base.food_id, base.food_name, base.unit = r.food.id, r.food.name, r.unit
    base.confidence = round(r.match_score / 100, 2)
    if r.status is ItemStatus.OK:
        base.status, base.quantity, base.grams = "ok", parsed.quantity, round(r.grams or 0, 1)
        if not parsed.quantity_given:  # "I have roti": assume one, but say we're unsure
            base.confidence = min(base.confidence, 0.5)
    else:
        base.status = "needs_unit"
    return base


def apply_update(state: InterviewState, out: TurnOutput, db: FoodDatabase) -> InterviewState:
    s = state.model_copy(deep=True)
    u = out.update
    s.goal = _merge_model(s.goal, u.goal)
    if u.remove_item_ids:
        s.items = [i for i in s.items if i.id not in set(u.remove_item_ids)]
    for add in u.add_items:
        s.items.append(match_item(db, s.next_item_id, add))
        s.next_item_id += 1
    if u.meal_times:
        replaced = {(t.slot, t.day_type) for t in u.meal_times}
        s.meal_times = [t for t in s.meal_times if (t.slot, t.day_type) not in replaced]
        s.meal_times += u.meal_times
    if u.diet_style:
        s.diet_style = u.diet_style
    for key in ("cuisines", "fasting_days", "must_keep_foods", "dislikes", "allergies"):
        setattr(s, key, _union(getattr(s, key), getattr(u, key)))
    s.cooking = _merge_model(s.cooking, u.cooking)
    s.eating_out = _merge_model(s.eating_out, u.eating_out)
    s.health = _merge_model(s.health, u.health)
    s.lifestyle = _merge_model(s.lifestyle, u.lifestyle)
    if u.practical_limits:
        s.practical_limits = u.practical_limits

    before = set(s.answered) | set(s.declined)
    for t in out.topics_answered:
        if t not in s.answered:
            s.answered.append(t)
    for t in out.topics_declined:
        if t not in s.declined and t not in REQUIRED:
            s.declined.append(t)
    s.topics_since_recap += len((set(s.answered) | set(s.declined)) - before)
    return s


# --- Completion rule (code, not the model) -----------------------------------------------

def _goal_complete(g: GoalUpdate) -> bool:
    if g.type is None:
        return False
    if g.type is GoalType.MAINTAIN:
        return True
    return g.target_kg is not None and (g.target_date is not None or g.pace is not None)


def _medical_complete(h: HealthUpdate, facts: UserFacts) -> bool:
    if h.weight_affecting_medication is None and h.medications:
        return False
    if facts.gender is Gender.FEMALE:
        return h.pregnant is not None and h.breastfeeding is not None
    return True


def missing_topics(state: InterviewState, facts: UserFacts) -> list[Topic]:
    done = set(state.answered) | set(state.declined)
    missing = [t for t in Topic if t not in done]
    # The model saying "answered" is not enough where the plan depends on the data.
    checks = {
        Topic.GOAL: _goal_complete(state.goal),
        Topic.TYPICAL_DAY: bool(state.items),
        Topic.MEDICAL: _medical_complete(state.health, facts),
    }
    for topic, ok in checks.items():
        if not ok and topic not in missing:
            missing.append(topic)
    return [t for t in Topic if t in missing]


def screening(state: InterviewState, facts: UserFacts) -> tuple[PlanDecision, list[str]]:
    h = state.health
    person = Person(age=facts.age, gender=facts.gender, height_cm=facts.height_cm,
                    weight_kg=facts.weight_kg,
                    activity=state.lifestyle.activity or ActivityLevel.SEDENTARY)
    result = screen(person, HealthScreen(
        pregnant=bool(h.pregnant), breastfeeding=bool(h.breastfeeding),
        conditions=frozenset(h.conditions),
        weight_affecting_medication=bool(h.weight_affecting_medication),
        disordered_eating_signs=bool(h.disordered_eating_signs)))
    return result.decision, [r.value for r in result.reasons]


def is_ready(state: InterviewState, facts: UserFacts) -> bool:
    """Ready for the summary: every topic covered, or a referral that ends the interview."""
    if state.referral_decision in (PlanDecision.GENERAL_GUIDANCE_ONLY, PlanDecision.BLOCKED):
        return True
    return not missing_topics(state, facts)


# --- Numbers guard -----------------------------------------------------------------------

_NUMBER_CLAIM = re.compile(
    r"\d[\d,.]*\s*(?:k?cals?\b|kilocalories|calories|kj\b|"
    r"g(?:rams?)?\s+(?:of\s+)?(?:protein|carbs?|carbohydrates?|fat|fib(?:re|er)|sugar))",
    re.I)


def has_number_claim(text: str) -> bool:
    return bool(_NUMBER_CLAIM.search(text))


def strip_number_claims(text: str) -> str:
    sentences = re.split(r"(?<=[.!?।])\s+", text)
    kept = [s for s in sentences if not has_number_claim(s)]
    return " ".join(kept).strip() or "Thanks! Let's keep going."


# --- Prompt ------------------------------------------------------------------------------

_LANGUAGE = {Language.EN: "English", Language.HI: "Hindi (Hinglish is fine)",
             Language.BN: "Bengali"}

SYSTEM = """You are a warm, expert dietitian in India interviewing a new client by chat to
learn what they USUALLY eat, so a personal plan can be built from their own meals.

How to talk:
- Reply in {language}. Short, friendly messages. Ask ONE thing at a time.
- This is a natural conversation, not a form. Skip what you already know.
- Ask for amounts when missing ("How many rotis, usually?"). Accept ranges and "it depends";
  record weekday and weekend separately if the user says they differ.
- Never give calorie, macro or nutrient numbers, targets or medical advice, and never comment
  on medicine doses. If asked, say the plan will cover it after the interview.
- If the user asks a quick question, answer briefly, then continue.

What to extract (in `update`), only from what the user actually said:
- Foods go in add_items, one per item, as "quantity unit food" in simple English or common
  transliteration: "2 roti", "1 katori moong dal", "1 cup chai", "1 plate rice".
  Units: piece, katori, bowl, cup, glass, plate, tbsp, tsp, slice, g, ml.
  To correct an item, put its id in remove_item_ids and add the right one.
- Map conditions to: diabetes, heart, kidney, liver, thyroid; anything else goes in
  other_conditions. weight_affecting_medication is true for any regular prescription medicine
  that can change weight or appetite (steroids, insulin, antidepressants, antipsychotics,
  thyroid medicine, anti-epileptics...). If unsure, set it true. Vitamins are false.
- disordered_eating_signs: true only for clear signs (bingeing, purging, starving, intense fear
  of weight gain).
- activity: sedentary (desk, little walking), light (1-3 exercise days), moderate (3-5), very
  (6-7), extra (physical job plus training). Set activity_unsure if unclear.
- Dates are ISO (YYYY-MM-DD); today is {today}.

Topics (mark a topic in topics_answered once the user has answered it, even "none"; mark
topics_declined if they prefer not to say):
{topics}

Client (from the sign-up form, do not ask again): {facts}
"""


def _facts_line(f: UserFacts) -> str:
    return (f"{f.name}, {f.age} y, {f.gender.value}, {f.height_cm:g} cm, "
            f"{f.weight_kg:g} kg")


def _state_view(state: InterviewState) -> str:
    """A compact view of what we know, so older turns can drop out of the prompt."""
    lines = [f"goal: {state.goal.model_dump(exclude_none=True, mode='json')}"]
    for i in state.items:
        note = {"ok": "", "unknown_food": " (not in our food list)",
                "needs_unit": " (amount unclear)"}[i.status]
        lines.append(f"[{i.id}] {i.slot.value}/{i.day_type.value}: {i.text}{note}")
    for key in ("meal_times", "diet_style", "cuisines", "fasting_days", "must_keep_foods",
                "dislikes", "allergies", "cooking", "eating_out", "health", "lifestyle",
                "practical_limits"):
        value = getattr(state, key)
        dumped = value.model_dump(exclude_none=True, exclude_defaults=True, mode="json") \
            if isinstance(value, BaseModel) else value
        if dumped not in (None, [], {}, ""):
            lines.append(f"{key}: {dumped}")
    return "\n".join(lines)


_SUMMARY = ("a short summary ('You usually eat... Your goal is...') ending with 'Did I get "
            "that right?'; set summary_given true.")


def build_prompt(state: InterviewState, facts: UserFacts, today: date) -> str:
    topics = "\n".join(f"- {t.value}: {g}" for t, g in TOPIC_GUIDE.items())
    system = SYSTEM.format(language=_LANGUAGE[facts.language], today=today.isoformat(),
                           topics=topics, facts=_facts_line(facts))
    missing = missing_topics(state, facts)
    parts = [system, "What we know so far:\n" + _state_view(state)]
    unclear = [i for i in state.items if i.status != "ok" and not i.clarify_asked]
    if unclear:
        parts.append("Ask briefly about these items (what exactly, or how much): "
                     + "; ".join(f"[{i.id}] {i.text}" for i in unclear))
    decision = state.referral_decision
    if decision in (PlanDecision.GENERAL_GUIDANCE_ONLY, PlanDecision.BLOCKED):
        parts.append("SAFETY: because of their health answers, a calorie plan needs their "
                     "doctor. Kindly explain that we will share general healthy-eating "
                     "guidance and that they should see a doctor or registered dietitian "
                     "for a personal plan. Do not ask more questions; thank them warmly.")
    elif decision == PlanDecision.NO_DEFICIT:
        parts.append("SAFETY: a weight-loss deficit isn't safe for them without a doctor's "
                     "check. Do not promise weight loss; continue the interview normally.")
    if missing and decision not in (PlanDecision.GENERAL_GUIDANCE_ONLY, PlanDecision.BLOCKED):
        parts.append("Still to cover (in a natural order): "
                     + ", ".join(t.value for t in missing))
        if state.topics_since_recap >= RECAP_EVERY:
            parts.append("Start your reply with a one-line recap of the last few topics so "
                         "the user can correct it.")
        if len(missing) <= 2:
            parts.append("If the user's message covers everything still to cover, give the "
                         "summary now instead of another question: " + _SUMMARY)
    elif not state.summary_shown:
        parts.append("All topics are covered. " + _SUMMARY)
    else:
        parts.append("You showed the summary. If the user confirms it, set "
                     "summary_confirmed true and tell them to review their profile below. "
                     "If they correct something, update it and ask again.")
    return "\n\n".join(parts)


# --- One turn ----------------------------------------------------------------------------

class TurnResult(BaseModel):
    reply: str
    state: InterviewState


def run_turn(llm: LLM, db: FoodDatabase, state: InterviewState, facts: UserFacts,
             history: list[Message], user_text: str, today: date) -> TurnResult:
    system = build_prompt(state, facts, today)
    messages = [*history[-HISTORY_MESSAGES:], Message("user", user_text)]
    out = llm.complete(system, messages, TurnOutput)
    if has_number_claim(out.reply):  # one retry, then cut the offending sentences
        retry = llm.complete(system + "\n\nIMPORTANT: your last reply contained calorie or "
                             "nutrient numbers. Rewrite it without any.", messages, TurnOutput)
        out = retry.model_copy(update={"reply": strip_number_claims(retry.reply)})

    asked = {i.id for i in state.items if i.status != "ok"}
    new = apply_update(state, out, db)
    new.user_turns += 1
    for item in new.items:
        if item.id in asked:
            item.clarify_asked = True
    if state.topics_since_recap >= RECAP_EVERY:  # this reply carried the asked-for recap
        new.topics_since_recap -= state.topics_since_recap

    decision, reasons = screening(new, facts)
    new.referral = reasons
    new.referral_decision = decision.value if decision is not PlanDecision.FULL_PLAN else None
    ready = is_ready(new, facts)
    if ready and state.summary_shown and out.summary_confirmed:
        new.confirmed = True
    if ready and out.summary_given:
        new.summary_shown = True
    return TurnResult(reply=out.reply, state=new)


GREETINGS = {
    Language.EN: ("Hi {name}! I'm your dietitian. I'll ask about what you usually eat, so your "
                  "plan is built from your own meals. It takes about 10 minutes. First, what "
                  "would you like to achieve: lose weight, gain, or stay where you are?"),
    Language.HI: ("नमस्ते {name}! मैं आपकी डाइटिशियन हूँ। मैं पूछूँगी कि आप आमतौर पर क्या खाते "
                  "हैं, ताकि आपका प्लान आपके अपने खाने से बने। लगभग 10 मिनट लगेंगे। पहले बताइए, "
                  "आप क्या चाहते हैं: वज़न कम करना, बढ़ाना, या जैसा है वैसा रखना?"),
    Language.BN: ("নমস্কার {name}! আমি আপনার ডায়েটিশিয়ান। আপনি সাধারণত কী খান তা জিজ্ঞেস করব, "
                  "যাতে আপনার প্ল্যান আপনার নিজের খাবার দিয়েই তৈরি হয়। প্রায় ১০ মিনিট লাগবে। "
                  "প্রথমে বলুন, আপনি কী চান: ওজন কমাতে, বাড়াতে, নাকি যেমন আছে তেমন রাখতে?"),
}


def greeting(facts: UserFacts) -> str:
    return GREETINGS[facts.language].format(name=facts.name.split()[0])
