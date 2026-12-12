"""A scripted stand-in for the LLM: returns queued outputs and records every prompt."""

from typing import Any

from nutrition_api.agents.interview import ProfileUpdate, TurnOutput
from nutrition_api.llm import LLMError, Message
from pydantic import BaseModel


class ScriptedLLM:
    def __init__(self, outputs: list[BaseModel | Exception] | None = None) -> None:
        self.outputs = list(outputs or [])
        self.calls: list[tuple[str, list[Message]]] = []

    def push(self, *outputs: BaseModel | Exception) -> None:
        self.outputs.extend(outputs)

    def complete(self, system: str, messages: list[Message], schema: type) -> Any:
        self.calls.append((system, list(messages)))
        if not self.outputs:
            raise LLMError("script ran out")
        out = self.outputs.pop(0)
        if isinstance(out, Exception):
            raise out
        assert isinstance(out, schema), f"expected {schema.__name__}, got {type(out).__name__}"
        return out


def turn(reply: str = "Okay! Next question?", answered: tuple[str, ...] = (),
         declined: tuple[str, ...] = (), summary_given: bool = False,
         summary_confirmed: bool = False, **update: Any) -> TurnOutput:
    return TurnOutput(reply=reply, update=ProfileUpdate.model_validate(update),
                      topics_answered=list(answered), topics_declined=list(declined),
                      summary_given=summary_given, summary_confirmed=summary_confirmed)


# A complete interview for the engine-doc persona (30 M, 90 kg -> 80 kg), as LLM outputs.
FULL_INTERVIEW: list[tuple[str, TurnOutput]] = [
    ("I want to lose weight, to 80 kg in 6 months, for my health",
     turn(answered=("goal",), goal={"type": "lose", "target_kg": 80, "pace": "moderate",
                                    "reason": "health"})),
    ("I eat breakfast at 9, lunch at 2, snacks at 6 and dinner at 10",
     turn(answered=("meal_pattern",), meal_times=[
         {"slot": "breakfast", "time": "09:00"}, {"slot": "lunch", "time": "14:00"},
         {"slot": "evening_snack", "time": "18:00"}, {"slot": "dinner", "time": "22:00"}])),
    ("Breakfast is 2 parathas, lunch 3 roti with a katori of dal, dinner rice and chicken",
     turn(answered=("typical_day",), add_items=[
         {"slot": "breakfast", "text": "2 aloo paratha"},
         {"slot": "lunch", "text": "3 roti"},
         {"slot": "lunch", "text": "1 katori dal"},
         {"slot": "dinner", "text": "1 plate rice"},
         {"slot": "dinner", "text": "1 katori chicken curry"}])),
    ("2 cups of chai with sugar, no alcohol",
     turn(answered=("beverages",), add_items=[{"slot": "evening_snack", "text": "2 cup chai"}])),
    ("My mother cooks with mustard oil, fried food twice a week",
     turn(answered=("cooking",), cooking={"who_cooks": "mother", "oil_type": "mustard",
                                          "fried_food_per_week": 2})),
    ("Eat out on weekends, usually biryani",
     turn(answered=("eating_out",), eating_out={"times_per_week": 1,
                                                "usual_orders": ["biryani"]})),
    ("Non-veg, Bengali food, I can't give up fish. Hate karela.",
     turn(answered=("food_style",), diet_style="non_veg", cuisines=["Bengali"],
          must_keep_foods=["fish"], dislikes=["karela"])),
    ("No allergies", turn(answered=("allergies",))),
    ("No conditions, no medicines",
     turn(answered=("medical",), health={"weight_affecting_medication": False})),
    ("Desk job, walk 30 minutes 3 days a week, sleep 7 hours",
     turn(answered=("lifestyle",), lifestyle={"activity": "light", "job_type": "desk",
                                              "sleep_hours": 7})),
    ("No limits really", turn(reply="You usually eat... Did I get that right?",
                              answered=("practical_limits",), summary_given=True)),
    ("Yes that's right", turn(reply="Great! Please review your profile below.",
                              summary_confirmed=True)),
]
