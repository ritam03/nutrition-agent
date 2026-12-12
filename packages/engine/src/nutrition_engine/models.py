"""Input and output types. Frozen dataclasses: the engine never mutates its inputs."""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass
from datetime import date
from enum import StrEnum
from types import MappingProxyType

from . import constants as c


class Gender(StrEnum):
    MALE = "male"
    FEMALE = "female"
    OTHER = "other"


class ActivityLevel(StrEnum):
    SEDENTARY = "sedentary"
    LIGHT = "light"
    MODERATE = "moderate"
    VERY = "very"
    EXTRA = "extra"


class GoalType(StrEnum):
    LOSE = "lose"
    GAIN = "gain"
    MAINTAIN = "maintain"


class Pace(StrEnum):
    SLOW = "slow"
    MODERATE = "moderate"
    FAST = "fast"
    MAX = "max"


class BmiCategory(StrEnum):
    UNDERWEIGHT = "underweight"
    NORMAL = "normal"
    OVERWEIGHT = "overweight"
    OBESE = "obese"


class Condition(StrEnum):
    DIABETES = "diabetes"
    HEART = "heart"
    KIDNEY = "kidney"
    LIVER = "liver"
    THYROID = "thyroid"


class PlanDecision(StrEnum):
    """Ordered from least to most restrictive."""

    FULL_PLAN = "full_plan"
    NO_DEFICIT = "no_deficit"  # maintain/gain only (gain only if underweight)
    GENERAL_GUIDANCE_ONLY = "general_guidance_only"  # no calorie numbers at all
    BLOCKED = "blocked"


class ReferralReason(StrEnum):
    UNDER_18 = "under_18"
    AGE_OUT_OF_RANGE = "age_out_of_range"
    PREGNANCY = "pregnancy"
    MEDICAL_CONDITION = "medical_condition"
    MEDICATION = "medication"
    HIGH_BMI = "high_bmi"
    UNDERWEIGHT = "underweight"
    DISORDERED_EATING = "disordered_eating"


class LimitingRule(StrEnum):
    """Which hard limit capped the deficit or surplus."""

    CALORIE_FLOOR = "calorie_floor"
    MAX_WEEKLY_LOSS_PCT = "max_weekly_loss_pct"
    MAX_DEFICIT_PCT_TDEE = "max_deficit_pct_tdee"
    MAX_DEFICIT_KCAL = "max_deficit_kcal"
    MAX_SURPLUS_KCAL = "max_surplus_kcal"
    MAX_WEEKLY_GAIN_PCT = "max_weekly_gain_pct"


class LogStatus(StrEnum):
    LOGGED = "logged"
    PARTIAL = "partial"
    ASSUMED = "assumed"


class RecalcReason(StrEnum):
    SCHEDULED = "scheduled"
    WEIGHT_CHANGE = "weight_change"
    PLATEAU = "plateau"


@dataclass(frozen=True)
class Person:
    age: int
    gender: Gender
    height_cm: float
    weight_kg: float
    activity: ActivityLevel
    activity_unsure: bool = False

    def __post_init__(self) -> None:
        # Age is range-checked by safety screening so under-18s get a clear "blocked" result.
        if self.age < 1:
            raise ValueError("age must be positive")
        if not c.MIN_HEIGHT_CM <= self.height_cm <= c.MAX_HEIGHT_CM:
            raise ValueError(f"height must be {c.MIN_HEIGHT_CM}-{c.MAX_HEIGHT_CM} cm")
        if not c.MIN_WEIGHT_KG <= self.weight_kg <= c.MAX_WEIGHT_KG:
            raise ValueError(f"weight must be {c.MIN_WEIGHT_KG}-{c.MAX_WEIGHT_KG} kg")


@dataclass(frozen=True)
class Goal:
    type: GoalType
    target_weight_kg: float | None = None
    deadline_days: int | None = None
    pace: Pace | None = None

    def __post_init__(self) -> None:
        if self.type is GoalType.MAINTAIN:
            return
        if self.target_weight_kg is None:
            raise ValueError("lose and gain goals need a target weight")
        if self.deadline_days is None and self.pace is None:
            raise ValueError("lose and gain goals need a deadline or a pace")
        if self.deadline_days is not None and self.deadline_days < 1:
            raise ValueError("deadline must be at least 1 day")


@dataclass(frozen=True)
class HealthScreen:
    """Answers from the interview's medical section, already classified."""

    pregnant: bool = False
    breastfeeding: bool = False
    conditions: frozenset[Condition] = frozenset()
    # True when any regular medicine affects weight, appetite or blood sugar.
    weight_affecting_medication: bool = False
    disordered_eating_signs: bool = False


@dataclass(frozen=True)
class Screening:
    decision: PlanDecision
    reasons: tuple[ReferralReason, ...]
    allowed_goals: frozenset[GoalType]

    def allows(self, goal_type: GoalType) -> bool:
        return goal_type in self.allowed_goals


@dataclass(frozen=True)
class Audit:
    """E13: what went in, which formulas ran, and the unrounded intermediate values."""

    formula_version: str
    inputs: Mapping[str, object]
    calculations: Mapping[str, object]

    @staticmethod
    def of(inputs: dict[str, object], calculations: dict[str, object]) -> Audit:
        return Audit(c.FORMULA_VERSION, MappingProxyType(inputs),
                     MappingProxyType(calculations))


@dataclass(frozen=True)
class Targets:
    bmr: int
    tdee: int
    kcal_per_day: int
    weekly_kcal: int
    daily_offset_kcal: int  # negative = deficit, positive = surplus
    floor_kcal: int
    protein_g: int
    protein_range_g: tuple[int, int]
    fat_g: int
    carbs_g: int
    fibre_g: int
    water_ml: int
    expected_weekly_change_kg: float
    deadline_days: int | None  # None when the goal can't be reached safely by diet
    requested_deadline_days: int | None
    deadline_extended: bool
    limiting_rule: LimitingRule | None
    goal_achievable: bool
    warnings: tuple[str, ...]
    audit: Audit


@dataclass(frozen=True)
class TargetResult:
    screening: Screening
    targets: Targets | None  # None whenever screening does not allow this goal


@dataclass(frozen=True)
class TrendPoint:
    day: date
    weight_kg: float
    trend_kg: float


@dataclass(frozen=True)
class DayLog:
    day: date
    intake_kcal: float
    status: LogStatus


@dataclass(frozen=True)
class AdaptiveTdee:
    value: float
    formula: float
    observed: float | None
    weight: float  # share of the observed value in the blend
    used_observed: bool


@dataclass(frozen=True)
class Rebalance:
    adjusted_targets: tuple[int, ...]
    unrecovered_kcal: int


class UnsafeTargetWeight(ValueError):
    """The target weight lies outside the healthy BMI range for this goal."""

    def __init__(self, message: str, limit_kg: float) -> None:
        super().__init__(message)
        self.limit_kg = limit_kg
