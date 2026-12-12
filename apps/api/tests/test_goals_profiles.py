from datetime import timedelta

import pytest
from fastapi.testclient import TestClient
from nutrition_api.services import today

from .conftest import FORM

PROFILE = {
    "meal_pattern": [{"slot": "breakfast", "time": "08:30"}, {"slot": "lunch", "time": "13:30"}],
    "items": [
        {"slot": "breakfast", "food_text": "poha", "quantity": 1, "unit": "plate"},
        {"slot": "lunch", "food_text": "roti", "quantity": 3},
        {"slot": "lunch", "food_text": "dal", "quantity": 1, "unit": "katori"},
        {"slot": "lunch", "food_text": "aloo posto"},
        {"slot": "evening_snack", "food_text": "chai"},
        {"slot": "dinner", "food_id": "paneer", "food_text": "paneer"},
    ],
    "diet_style": "veg",
    "health": {"pregnant": False, "conditions": [], "medications": [],
               "weight_affecting_medication": False},
    "lifestyle": {"activity": "light"},
}


def profile(client: TestClient, headers, **health) -> dict:
    body = {**PROFILE, "health": {**PROFILE["health"], **health}}
    r = client.post("/v1/profiles", json=body, headers=headers)
    assert r.status_code == 201, r.text
    return r.json()


# --- Profiles ----------------------------------------------------------------------------

def test_profile_items_matched_with_portions(client: TestClient, user) -> None:
    p = profile(client, user)
    items = {i["food_text"]: i for i in p["items"]}
    assert items["roti"]["food_id"] == "roti" and items["roti"]["grams"] == 120
    assert items["dal"]["grams"] == 150
    assert items["poha"]["grams"] == 200
    # No count given: one portion assumed, with low confidence.
    assert items["chai"]["grams"] == 150 and items["chai"]["confidence"] <= 0.5
    # Weight-unit food with no amount: matched but grams left for the plan step.
    assert items["paneer"]["food_id"] == "paneer" and items["paneer"]["grams"] is None
    assert p["unmatched"] == ["aloo posto"]
    assert p["version"] == 1


def test_profile_versions_and_latest(client: TestClient, user) -> None:
    assert client.get("/v1/profiles/latest", headers=user).status_code == 404
    profile(client, user)
    profile(client, user)
    assert client.get("/v1/profiles/latest", headers=user).json()["version"] == 2


def test_profile_unknown_conversation(client: TestClient, user) -> None:
    r = client.post("/v1/profiles", json={**PROFILE, "conversation_id":
                                          "00000000-0000-0000-0000-000000000000"},
                    headers=user)
    assert r.status_code == 422


def test_profile_validation(client: TestClient, user) -> None:
    bad = {**PROFILE, "items": [{"slot": "brunch", "food_text": "x"}]}
    assert client.post("/v1/profiles", json=bad, headers=user).status_code == 422


# --- Goals -------------------------------------------------------------------------------

def test_persona_goal_matches_engine_doc(client: TestClient, user) -> None:
    profile(client, user)  # lightly active, like the engine-doc persona
    r = client.post("/v1/goals", json={"type": "lose", "target_kg": 80, "target_date":
                                       str(today() + timedelta(days=168))}, headers=user)
    assert r.status_code == 200, r.text
    g = r.json()
    assert g["accepted"] and g["targets"]["kcal_per_day"] == 2144
    assert g["targets"]["audit"]["formula_version"].startswith("engine-")
    assert g["suggested_target_date"] is None
    active = client.get("/v1/goals/active", headers=user).json()
    assert active["targets"]["kcal_per_day"] == 2144


def test_unsafe_deadline_gets_a_later_date(client: TestClient, user) -> None:
    profile(client, user)
    r = client.post("/v1/goals", json={"type": "lose", "target_kg": 80, "target_date":
                                       str(today() + timedelta(days=56))}, headers=user).json()
    assert r["accepted"]
    assert r["suggested_target_date"] == str(today() + timedelta(days=119))
    assert r["targets"]["kcal_per_day"] == 1952


def test_no_profile_uses_sedentary(client: TestClient, user) -> None:
    r = client.post("/v1/goals", json={"type": "maintain"}, headers=user).json()
    assert r["targets"]["kcal_per_day"] == 2271  # 1892.5 x 1.2


def test_new_goal_replaces_old(client: TestClient, user) -> None:
    client.post("/v1/goals", json={"type": "maintain"}, headers=user)
    client.post("/v1/goals", json={"type": "lose", "target_kg": 85, "pace": "slow"},
                headers=user)
    assert client.get("/v1/goals/active", headers=user).json()["targets"][
        "daily_offset_kcal"] < 0


def test_diabetes_gets_referral_not_plan(client: TestClient, user) -> None:
    profile(client, user, conditions=["diabetes"])
    r = client.post("/v1/goals", json={"type": "maintain"}, headers=user).json()
    assert not r["accepted"] and r["targets"] is None
    assert r["decision"] == "general_guidance_only"
    assert r["referral_reasons"] == ["medical_condition"]
    export = client.get("/v1/me/export", headers=user).json()
    assert [x["reason"] for x in export["referrals"]] == ["medical_condition"]
    # Asking again doesn't duplicate the referral.
    client.post("/v1/goals", json={"type": "maintain"}, headers=user)
    assert len(client.get("/v1/me/export", headers=user).json()["referrals"]) == 1


def test_high_bmi_cannot_lose_but_can_maintain(client: TestClient, auth) -> None:
    headers = auth()
    client.put("/v1/me", json={**FORM, "weight_kg": 120, "height_cm": 180}, headers=headers)
    lose = client.post("/v1/goals", json={"type": "lose", "target_kg": 100, "pace": "slow"},
                       headers=headers).json()
    assert not lose["accepted"] and lose["decision"] == "no_deficit"
    keep = client.post("/v1/goals", json={"type": "maintain"}, headers=headers).json()
    assert keep["accepted"] and keep["referral_reasons"] == ["high_bmi"]


def test_unsafe_target_weight(client: TestClient, user) -> None:
    r = client.post("/v1/goals", json={"type": "lose", "target_kg": 55, "pace": "slow"},
                    headers=user)
    assert r.status_code == 422
    assert r.json()["detail"]["limit_kg"] == pytest.approx(59.6, abs=0.1)


@pytest.mark.parametrize(
    "body",
    [
        {"type": "lose", "target_kg": 95, "pace": "slow"},  # above current weight
        {"type": "lose", "target_kg": 80, "target_date": "2020-01-01"},  # past
        {"type": "lose", "target_kg": 80},  # no date or pace
        {"type": "gain"},  # no target
    ],
)
def test_bad_goals(client: TestClient, user, body: dict) -> None:
    assert client.post("/v1/goals", json=body, headers=user).status_code == 422


def test_goal_needs_signup(client: TestClient, auth) -> None:
    assert client.post("/v1/goals", json={"type": "maintain"},
                       headers=auth()).status_code == 404
    assert client.get("/v1/goals/active", headers=auth()).status_code == 404
