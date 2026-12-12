"""Referral rules (PRD Safety section). Every calorie target passes through `screen` first."""

from . import constants as c
from .energy import bmi
from .models import (
    GoalType,
    HealthScreen,
    Person,
    PlanDecision,
    ReferralReason,
    Screening,
)

_ORDER = list(PlanDecision)  # least to most restrictive


def screen(person: Person, health: HealthScreen) -> Screening:
    """Collect every reason that applies; the most restrictive decision wins."""
    found: list[tuple[ReferralReason, PlanDecision]] = []

    if person.age < c.MIN_AGE:
        found.append((ReferralReason.UNDER_18, PlanDecision.BLOCKED))
    elif person.age > c.MAX_AGE:
        found.append((ReferralReason.AGE_OUT_OF_RANGE, PlanDecision.BLOCKED))

    if health.pregnant or health.breastfeeding:
        found.append((ReferralReason.PREGNANCY, PlanDecision.GENERAL_GUIDANCE_ONLY))
    if health.conditions:
        found.append((ReferralReason.MEDICAL_CONDITION, PlanDecision.GENERAL_GUIDANCE_ONLY))
    if health.weight_affecting_medication:
        found.append((ReferralReason.MEDICATION, PlanDecision.GENERAL_GUIDANCE_ONLY))

    value = bmi(person.weight_kg, person.height_cm)
    if value >= c.BMI_REFERRAL_AT:
        found.append((ReferralReason.HIGH_BMI, PlanDecision.NO_DEFICIT))
    if value < c.BMI_UNDERWEIGHT_BELOW:
        found.append((ReferralReason.UNDERWEIGHT, PlanDecision.NO_DEFICIT))
    if health.disordered_eating_signs:
        found.append((ReferralReason.DISORDERED_EATING, PlanDecision.NO_DEFICIT))

    decision = max((d for _, d in found), key=_ORDER.index, default=PlanDecision.FULL_PLAN)
    reasons = tuple(r for r, _ in found)
    return Screening(decision, reasons, _allowed_goals(decision, reasons))


def _allowed_goals(decision: PlanDecision, reasons: tuple[ReferralReason, ...]) -> frozenset:
    if decision is PlanDecision.FULL_PLAN:
        return frozenset(GoalType)
    if decision is PlanDecision.NO_DEFICIT:
        allowed = {GoalType.MAINTAIN}
        # Gaining is only sensible for the underweight, and never with high BMI.
        if reasons == (ReferralReason.UNDERWEIGHT,):
            allowed.add(GoalType.GAIN)
        return frozenset(allowed)
    return frozenset()
