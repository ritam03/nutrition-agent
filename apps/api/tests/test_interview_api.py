"""Interview endpoints: start/resume, turns, LLM failures, finishing into a profile and goal."""

import uuid

import pytest
from fastapi.testclient import TestClient
from nutrition_api.llm import LLMBusy, LLMError, get_llm
from nutrition_api.main import app
from nutrition_api.settings import settings

from .conftest import FORM
from .fakes import FULL_INTERVIEW, ScriptedLLM, turn


@pytest.fixture
def llm():
    fake = ScriptedLLM()
    app.dependency_overrides[get_llm] = lambda: fake
    yield fake
    app.dependency_overrides.pop(get_llm, None)


def start(client: TestClient, headers) -> dict:
    r = client.post("/v1/interviews", headers=headers)
    assert r.status_code == 200, r.text
    return r.json()


def say(client: TestClient, headers, conv_id: str, text: str, status: int = 200) -> dict:
    r = client.post(f"/v1/interviews/{conv_id}/messages", json={"text": text}, headers=headers)
    assert r.status_code == status, r.text
    return r.json()


def test_start_needs_the_form(client, auth):
    assert client.post("/v1/interviews", headers=auth()).status_code == 404


def test_start_greets_and_resumes(client, user, llm):
    first = start(client, user)
    assert first["messages"][0]["role"] == "agent" and "Test" in first["messages"][0]["text"]
    assert first["ready"] is False and "goal" in first["missing"] and llm.calls == []
    again = start(client, user)
    assert again["id"] == first["id"]
    assert client.get(f"/v1/interviews/{first['id']}", headers=user).json()["id"] == first["id"]


def test_turn_stores_messages_and_matched_items(client, user, llm):
    conv = start(client, user)
    llm.push(turn(reply="How many cups of chai?", answered=("typical_day",),
                  add_items=[{"slot": "lunch", "text": "3 roti"},
                             {"slot": "lunch", "text": "1 plate zzqx blorp"}]))
    out = say(client, user, conv["id"], "Lunch is 3 roti and zzqx")
    assert [m["role"] for m in out["messages"]] == ["agent", "user", "agent"]
    assert out["messages"][-1]["text"] == "How many cups of chai?"
    roti, odd = out["items"]
    assert roti["status"] == "ok" and roti["grams"] > 0 and odd["status"] == "unknown_food"
    assert "typical_day" in out["covered"]
    # the model saw the greeting as history
    assert llm.calls[0][1][0].role == "agent"


@pytest.mark.parametrize(("error", "code"), [(LLMBusy("429"), 503), (LLMError("bad"), 502)])
def test_llm_failures_store_nothing(client, user, llm, error, code):
    conv = start(client, user)
    llm.push(error)
    say(client, user, conv["id"], "hello", status=code)
    assert len(client.get(f"/v1/interviews/{conv['id']}", headers=user).json()["messages"]) == 1


def test_other_users_cannot_see_an_interview(client, user, auth, llm):
    conv = start(client, user)
    other = auth(uuid.uuid4())
    assert client.put("/v1/me", json=FORM, headers=other).status_code == 200
    assert client.get(f"/v1/interviews/{conv['id']}", headers=other).status_code == 404
    say(client, other, conv["id"], "hi", status=404)


def test_finish_before_ready_is_refused(client, user, llm):
    conv = start(client, user)
    r = client.post(f"/v1/interviews/{conv['id']}/finish", headers=user)
    assert r.status_code == 409 and "goal" in r.json()["detail"]["missing"]


def run_full(client, user, llm) -> dict:
    conv = start(client, user)
    out = conv
    for text, output in FULL_INTERVIEW:
        llm.push(output)
        out = say(client, user, conv["id"], text)
    return out


def test_full_interview_to_profile_and_goal(client, user, llm):
    out = run_full(client, user, llm)
    assert out["ready"] and out["confirmed"] and out["missing"] == []
    r = client.post(f"/v1/interviews/{out['id']}/finish", headers=user)
    assert r.status_code == 200, r.text
    body = r.json()
    assert body["goal"]["accepted"] and body["goal"]["targets"]["kcal_per_day"] >= 1500
    profile = body["profile"]
    assert profile["version"] == 1 and profile["data"]["diet_style"] == "non_veg"
    assert any(i["food_text"] == "3 roti" and i["grams"] for i in profile["items"])
    assert client.get("/v1/profiles/latest", headers=user).json()["id"] == profile["id"]
    # finished: no more turns, and a new start opens a fresh interview
    say(client, user, out["id"], "one more thing", status=409)
    assert client.post(f"/v1/interviews/{out['id']}/finish", headers=user).status_code == 409
    assert start(client, user)["id"] != out["id"]


def test_finish_uses_the_reviewed_items(client, user, llm):
    out = run_full(client, user, llm)
    edited = [{"slot": "lunch", "food_text": "roti", "food_id": "roti", "quantity": 2}]
    r = client.post(f"/v1/interviews/{out['id']}/finish", json={"items": edited}, headers=user)
    items = r.json()["profile"]["items"]
    assert len(items) == 1 and items[0]["quantity"] == 2


def test_referral_finishes_with_guidance(client, user, llm):
    conv = start(client, user)
    llm.push(turn(reply="Thank you for telling me. Please see your doctor...",
                  answered=("medical",), health={"conditions": ["kidney"]}))
    out = say(client, user, conv["id"], "I have kidney disease")
    assert out["ready"] and out["referral_ends_interview"]
    assert out["referral"] == ["medical_condition"]
    body = client.post(f"/v1/interviews/{conv['id']}/finish", headers=user).json()
    assert body["goal"]["accepted"] is False
    assert body["goal"]["decision"] == "general_guidance_only"


def test_unsafe_target_is_reported_not_raised(client, user, llm):
    script = list(FULL_INTERVIEW)
    script[0] = (script[0][0], turn(answered=("goal",), goal={"type": "lose", "target_kg": 50,
                                                              "pace": "slow"}))
    conv = start(client, user)
    for text, output in script:
        llm.push(output)
        say(client, user, conv["id"], text)
    body = client.post(f"/v1/interviews/{conv['id']}/finish", headers=user).json()
    assert body["goal"]["accepted"] is False and body["goal"]["decision"] == "unsafe_target"
    assert body["profile"]["version"] == 1


def test_turn_limit(client, user, llm, session):
    from nutrition_api import models as m
    conv = start(client, user)
    row = session.get(m.Conversation, uuid.UUID(conv["id"]))
    row.extracted = {**row.extracted, "user_turns": 80}
    session.commit()
    say(client, user, conv["id"], "hi", status=409)


def test_dev_token_off_by_default(client):
    assert client.post("/v1/dev/token", json={"email": "a@b.c"}).status_code == 404


def test_dev_token_refused_with_supabase(client, monkeypatch):
    monkeypatch.setattr(settings, "dev_auth", True)
    monkeypatch.setattr(settings, "supabase_url", "https://x.supabase.co")
    assert client.post("/v1/dev/token", json={"email": "a@b.c"}).status_code == 404


def test_dev_token_signs_in_locally(client, monkeypatch):
    monkeypatch.setattr(settings, "dev_auth", True)
    first = client.post("/v1/dev/token", json={"email": "Me@Example.com"}).json()
    again = client.post("/v1/dev/token", json={"email": "me@example.com "}).json()
    assert first["user_id"] == again["user_id"]
    headers = {"Authorization": f"Bearer {first['access_token']}"}
    assert client.get("/v1/me", headers=headers).status_code == 404  # signed in, no form yet
