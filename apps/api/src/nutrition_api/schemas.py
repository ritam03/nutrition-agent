"""Request and response models. Every LLM output (from M4) is validated against these too."""

import uuid
from datetime import date, datetime
from enum import StrEnum
from typing import Annotated, Literal

from nutrition_engine import ActivityLevel, Condition, Gender, GoalType, Pace
from pydantic import BaseModel, ConfigDict, Field, model_validator


class Language(StrEnum):
    EN = "en"
    HI = "hi"
    BN = "bn"


class Slot(StrEnum):
    EARLY_MORNING = "early_morning"
    BREAKFAST = "breakfast"
    MID_MORNING = "mid_morning"
    LUNCH = "lunch"
    EVENING_SNACK = "evening_snack"
    DINNER = "dinner"
    LATE_NIGHT = "late_night"


class DayType(StrEnum):
    ALL = "all"
    WEEKDAY = "weekday"
    WEEKEND = "weekend"


class DietStyle(StrEnum):
    VEG = "veg"
    EGGETARIAN = "eggetarian"
    NON_VEG = "non_veg"
    JAIN = "jain"
    VEGAN = "vegan"


# --- F1.1 basic form ---------------------------------------------------------------------

class UserIn(BaseModel):
    name: Annotated[str, Field(min_length=1, max_length=100)]
    # 1-120 here so an under-18 gets the friendly "blocked" message, not a validation error.
    age: Annotated[int, Field(ge=1, le=120)]
    gender: Gender
    height_cm: Annotated[float, Field(ge=120, le=220)]
    weight_kg: Annotated[float, Field(ge=30, le=250)]
    waist_cm: Annotated[float | None, Field(ge=40, le=250)] = None
    language: Language = Language.EN
    consent_terms: Literal[True]
    consent_disclaimer: Literal[True]
    consent_voice: bool = False
    keep_audio: bool = False


class UserOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    name: str
    age: int
    gender: Gender
    height_cm: float
    language: Language
    consent_voice_at: datetime | None
    keep_audio: bool
    latest_weight_kg: float | None = None


# --- Weigh-ins ---------------------------------------------------------------------------

class WeighInIn(BaseModel):
    date: date
    weight_kg: Annotated[float, Field(ge=30, le=250)]
    waist_cm: Annotated[float | None, Field(ge=40, le=250)] = None


class WeighInOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    date: date
    weight_kg: float
    waist_cm: float | None
    trend_kg: float | None


# --- FoodProfile (F1.2 interview output) -------------------------------------------------

class MealTime(BaseModel):
    slot: Slot
    time: Annotated[str | None, Field(pattern=r"^\d{2}:\d{2}$")] = None
    day_type: DayType = DayType.ALL


class ProfileItemIn(BaseModel):
    slot: Slot
    day_type: DayType = DayType.ALL
    food_text: Annotated[str, Field(min_length=1, max_length=200)]
    food_id: str | None = None
    quantity: Annotated[float | None, Field(gt=0, le=5000)] = None
    unit: str | None = None
    confidence: Annotated[float, Field(ge=0, le=1)] = 1.0


class HealthInfo(BaseModel):
    """None means 'not asked yet'; the interview may end only when each is answered."""

    pregnant: bool | None = None
    breastfeeding: bool | None = None
    conditions: list[Condition] = []
    other_conditions: list[str] = []
    medications: list[str] = []  # names only; the agent never comments on doses
    weight_affecting_medication: bool | None = None
    disordered_eating_signs: bool = False


class Lifestyle(BaseModel):
    activity: ActivityLevel | None = None
    activity_unsure: bool = False
    job_type: str | None = None
    exercise: str | None = None
    exercise_days_per_week: Annotated[int | None, Field(ge=0, le=7)] = None
    steps_per_day: Annotated[int | None, Field(ge=0, le=60000)] = None
    sleep_hours: Annotated[float | None, Field(ge=0, le=16)] = None
    stress: str | None = None


class Cooking(BaseModel):
    who_cooks: str | None = None
    oil_type: str | None = None
    oil_tsp_per_day: Annotated[float | None, Field(ge=0, le=40)] = None
    fried_food_per_week: Annotated[int | None, Field(ge=0, le=21)] = None


class EatingOut(BaseModel):
    times_per_week: Annotated[float | None, Field(ge=0, le=21)] = None
    usual_orders: list[str] = []


class FoodProfileIn(BaseModel):
    meal_pattern: list[MealTime] = []
    items: list[ProfileItemIn] = []
    diet_style: DietStyle | None = None
    cuisines: list[str] = []
    fasting_days: list[str] = []
    must_keep_foods: list[str] = []
    dislikes: list[str] = []
    allergies: list[str] = []
    cooking: Cooking = Cooking()
    eating_out: EatingOut = EatingOut()
    health: HealthInfo = HealthInfo()
    lifestyle: Lifestyle = Lifestyle()
    practical_limits: str | None = None
    goal_reason: str | None = None
    unknown_fields: list[str] = []  # required slots the user chose not to answer
    conversation_id: uuid.UUID | None = None


class ProfileItemOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    slot: Slot
    day_type: DayType
    food_text: str
    food_id: str | None
    quantity: float | None
    unit: str | None
    grams: float | None
    confidence: float


class FoodProfileOut(BaseModel):
    id: uuid.UUID
    version: int
    created_at: datetime
    data: dict
    items: list[ProfileItemOut]
    unmatched: list[str]  # foods the plan step must estimate


# --- Goals and targets -------------------------------------------------------------------

class GoalIn(BaseModel):
    type: GoalType
    target_kg: Annotated[float | None, Field(ge=30, le=250)] = None
    target_date: date | None = None
    pace: Pace | None = None
    reason: str | None = None

    @model_validator(mode="after")
    def _needs_target(self) -> "GoalIn":
        if self.type is not GoalType.MAINTAIN:
            if self.target_kg is None:
                raise ValueError("lose and gain goals need target_kg")
            if self.target_date is None and self.pace is None:
                raise ValueError("lose and gain goals need target_date or pace")
        return self


class GoalOut(BaseModel):
    id: uuid.UUID | None
    accepted: bool
    decision: str
    referral_reasons: list[str]
    targets: dict | None
    suggested_target_date: date | None = None
    message: str


# --- Logging -----------------------------------------------------------------------------

class LogItemIn(BaseModel):
    food_id: str
    # Counts and grams share this field; the engine caps any item at 5 kg.
    quantity: Annotated[float, Field(gt=0, le=5000)] = 1
    unit: str | None = None  # food's default unit when omitted


class LogIn(BaseModel):
    date: date
    slot: Slot
    text: Annotated[str | None, Field(max_length=500)] = None
    items: list[LogItemIn] = []
    source: Literal["tap", "voice", "text"] = "text"
    notes: Annotated[str | None, Field(max_length=1000)] = None

    @model_validator(mode="after")
    def _text_or_items(self) -> "LogIn":
        if not self.text and not self.items:
            raise ValueError("give text or items")
        return self


class NutrientsOut(BaseModel):
    kcal: float
    protein_g: float
    carbs_g: float
    fat_g: float
    fibre_g: float
    sugar_g: float
    sodium_mg: float


class LogItemOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    food_id: str
    food_name: str
    quantity: float
    unit: str
    grams: float
    kcal: float
    protein_g: float
    estimated: bool


class Unresolved(BaseModel):
    text: str
    reason: Literal["unknown_food", "needs_unit"]
    candidates: list[str]  # food ids, best first


class LogOut(BaseModel):
    id: uuid.UUID
    date: date
    slot: Slot
    source: str
    status: str
    items: list[LogItemOut]
    total: NutrientsOut
    unresolved: list[Unresolved] = []
    day_kcal: float
    day_kcal_left: float | None  # None until the user has targets


class DaySummary(BaseModel):
    date: date
    status: Literal["logged", "partial", "empty"]
    total: NutrientsOut
    target_kcal: int | None
    target_protein_g: int | None
    logs: list[LogOut]


# --- Foods -------------------------------------------------------------------------------

class FoodHit(BaseModel):
    id: str
    name: str
    score: float
    core: bool
    default_unit: str | None
    units: list[str]
    kcal_per_100g: float


class EstimateIn(BaseModel):
    text: Annotated[str, Field(min_length=1, max_length=500)]
