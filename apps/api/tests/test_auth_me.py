import uuid
from datetime import timedelta

import jwt
import pytest
from cryptography.hazmat.primitives.asymmetric import ec
from fastapi.testclient import TestClient
from nutrition_api import auth as auth_module
from nutrition_api.services import today
from nutrition_api.settings import settings

from .conftest import FORM, make_token

# --- Auth --------------------------------------------------------------------------------

def test_no_token_is_401(client: TestClient) -> None:
    assert client.get("/v1/me").status_code == 401


@pytest.mark.parametrize(
    "token",
    [
        make_token(uuid.uuid4(), secret="wrong-secret-wrong-secret-wrong!!"),
        make_token(uuid.uuid4(), exp_in=-10),
        make_token(uuid.uuid4(), aud="anon"),
        make_token("not-a-uuid"),
        "garbage",
    ],
)
def test_bad_tokens_are_401(client: TestClient, token: str) -> None:
    r = client.get("/v1/me", headers={"Authorization": f"Bearer {token}"})
    assert r.status_code == 401


def test_hs256_refused_when_no_secret(client: TestClient, monkeypatch) -> None:
    token = make_token(uuid.uuid4())
    monkeypatch.setattr(settings, "supabase_jwt_secret", "")
    assert client.get("/v1/me", headers={"Authorization": f"Bearer {token}"}).status_code == 401


def test_asymmetric_tokens_via_jwks(client: TestClient, monkeypatch) -> None:
    """Production path: Supabase signs with ES256; keys come from the project's JWKS."""
    private = ec.generate_private_key(ec.SECP256R1())
    user_id = uuid.uuid4()
    token = jwt.encode({"sub": str(user_id), "aud": "authenticated",
                        "exp": 4102444800}, private, algorithm="ES256",
                       headers={"kid": "k1"})

    class FakeJwks:
        def get_signing_key_from_jwt(self, _: str):
            return type("K", (), {"key": private.public_key()})()

    monkeypatch.setattr(settings, "supabase_url", "https://example.supabase.co")
    monkeypatch.setattr(auth_module, "_jwks_client", lambda: FakeJwks())
    assert auth_module.decode_token(token)["sub"] == str(user_id)

    monkeypatch.setattr(settings, "supabase_url", "")
    with pytest.raises(jwt.InvalidTokenError):
        auth_module.decode_token(token)


# --- F1.1 form ---------------------------------------------------------------------------

def test_signup_and_get(client: TestClient, auth) -> None:
    headers = auth()
    r = client.put("/v1/me", json={**FORM, "waist_cm": 95}, headers=headers)
    assert r.status_code == 200
    body = r.json()
    assert body["name"] == "Test User"
    assert body["latest_weight_kg"] == 90
    assert body["consent_voice_at"] is None
    assert client.get("/v1/me", headers=headers).json()["height_cm"] == 182


def test_get_before_signup_is_404(client: TestClient, auth) -> None:
    assert client.get("/v1/me", headers=auth()).status_code == 404


def test_under_18_blocked_and_nothing_stored(client: TestClient, auth) -> None:
    headers = auth()
    r = client.put("/v1/me", json={**FORM, "age": 17}, headers=headers)
    assert r.status_code == 403
    assert "18" in r.json()["detail"]
    assert client.get("/v1/me", headers=headers).status_code == 404


def test_over_80_rejected(client: TestClient, auth) -> None:
    assert client.put("/v1/me", json={**FORM, "age": 81}, headers=auth()).status_code == 422


@pytest.mark.parametrize("field", ["consent_terms", "consent_disclaimer"])
def test_required_consents(client: TestClient, auth, field: str) -> None:
    r = client.put("/v1/me", json={**FORM, field: False}, headers=auth())
    assert r.status_code == 422


@pytest.mark.parametrize(("field", "value"), [("height_cm", 100), ("weight_kg", 20)])
def test_form_ranges(client: TestClient, auth, field: str, value: float) -> None:
    assert client.put("/v1/me", json={**FORM, field: value}, headers=auth()).status_code == 422


def test_voice_consent_and_audio(client: TestClient, user) -> None:
    r = client.put("/v1/me", json={**FORM, "consent_voice": True, "keep_audio": True},
                   headers=user)
    assert r.json()["consent_voice_at"] is not None
    assert r.json()["keep_audio"] is True
    # Withdrawing voice consent also stops keeping audio.
    r = client.put("/v1/me", json={**FORM, "consent_voice": False, "keep_audio": True},
                   headers=user)
    assert r.json()["consent_voice_at"] is None
    assert r.json()["keep_audio"] is False


# --- Weigh-ins ---------------------------------------------------------------------------

def test_weigh_ins_upsert_and_trend(client: TestClient, user) -> None:
    d = today()
    client.post("/v1/weigh-ins", json={"date": str(d - timedelta(days=1)), "weight_kg": 89},
                headers=user)
    r = client.post("/v1/weigh-ins", json={"date": str(d), "weight_kg": 88.5}, headers=user)
    assert r.status_code == 200
    rows = r.json()
    assert [w["weight_kg"] for w in rows] == [89, 88.5]  # today's signup weight replaced
    assert rows[0]["trend_kg"] == 89
    assert rows[1]["trend_kg"] == pytest.approx(89 - 0.1 * 0.5, abs=0.01)


def test_weigh_in_future_date_rejected(client: TestClient, user) -> None:
    r = client.post("/v1/weigh-ins", json={"date": str(today() + timedelta(days=1)),
                                           "weight_kg": 80}, headers=user)
    assert r.status_code == 422


def test_weigh_in_needs_signup(client: TestClient, auth) -> None:
    r = client.post("/v1/weigh-ins", json={"date": str(today()), "weight_kg": 80},
                    headers=auth())
    assert r.status_code == 404


# --- DPDP: export and delete -------------------------------------------------------------

def test_export_and_delete(client: TestClient, user) -> None:
    client.post("/v1/logs", json={"date": str(today()), "slot": "lunch", "text": "2 roti"},
                headers=user)
    data = client.get("/v1/me/export", headers=user).json()
    assert data["user"]["name"] == "Test User"
    assert len(data["weigh_ins"]) == 1
    assert data["meal_logs"][0]["items"][0]["food_id"] == "roti"

    assert client.delete("/v1/me", headers=user).status_code == 204
    assert client.get("/v1/me", headers=user).status_code == 404
    assert client.get("/v1/weigh-ins", headers=user).json() == []
    assert client.get(f"/v1/days/{today()}", headers=user).json()["logs"] == []
