from datetime import timedelta

import pytest
from fastapi.testclient import TestClient
from nutrition_api.services import today


def log(client: TestClient, headers, **body):
    return client.post("/v1/logs", json={"date": str(today()), "slot": "lunch", **body},
                       headers=headers)


def test_text_log_two_roti_one_katori_dal(client: TestClient, user) -> None:
    client.post("/v1/goals", json={"type": "maintain"}, headers=user)
    r = log(client, user, text="2 roti, 1 katori dal")
    assert r.status_code == 201, r.text
    body = r.json()
    assert [i["food_id"] for i in body["items"]] == ["roti", "dal"]
    assert body["total"]["kcal"] == pytest.approx(255, abs=1)
    assert body["status"] == "logged"
    assert body["day_kcal"] == 255
    assert body["day_kcal_left"] == 2271 - 255


def test_partial_log_lists_unresolved(client: TestClient, user) -> None:
    body = log(client, user, text="2 roti, aloo posto").json()
    assert body["status"] == "partial"
    assert body["unresolved"][0]["reason"] == "unknown_food"
    assert body["day_kcal_left"] is None  # no goal yet


def test_nothing_recognised_is_not_saved(client: TestClient, user) -> None:
    r = log(client, user, text="aloo posto")
    assert r.status_code == 422
    assert r.json()["detail"]["unresolved"][0]["text"] == "aloo posto"
    assert client.get(f"/v1/days/{today()}", headers=user).json()["status"] == "empty"


def test_explicit_items(client: TestClient, user) -> None:
    r = log(client, user, source="tap", items=[
        {"food_id": "boiled_egg", "quantity": 2},
        {"food_id": "paneer", "quantity": 100, "unit": "g"},
    ])
    assert r.status_code == 201, r.text
    body = r.json()
    assert body["items"][0]["grams"] == 100
    assert body["total"]["kcal"] == pytest.approx(155 + 299, abs=1)


@pytest.mark.parametrize(
    ("items", "status"),
    [
        ([{"food_id": "nope"}], 422),
        ([{"food_id": "dal", "unit": "slice"}], 422),
        ([{"food_id": "indb:ASC107"}], 422),  # flagged INDB poori: not usable
        ([{"food_id": "roti", "quantity": 200}], 422),  # 8 kg of roti: over the limit
    ],
)
def test_bad_items(client: TestClient, user, items, status: int) -> None:
    assert log(client, user, items=items).status_code == status


def test_needs_text_or_items(client: TestClient, user) -> None:
    assert log(client, user).status_code == 422


def test_edit_window(client: TestClient, user) -> None:
    old = str(today() - timedelta(days=8))
    future = str(today() + timedelta(days=1))
    assert client.post("/v1/logs", json={"date": old, "slot": "lunch", "text": "roti"},
                       headers=user).status_code == 403
    assert client.post("/v1/logs", json={"date": future, "slot": "lunch", "text": "roti"},
                       headers=user).status_code == 422
    ok = str(today() - timedelta(days=7))
    assert client.post("/v1/logs", json={"date": ok, "slot": "lunch", "text": "roti"},
                       headers=user).status_code == 201


def test_replace_and_delete(client: TestClient, user) -> None:
    log_id = log(client, user, text="2 roti").json()["id"]
    r = client.put(f"/v1/logs/{log_id}", json={"date": str(today()), "slot": "dinner",
                                               "text": "3 roti"}, headers=user)
    assert r.status_code == 200
    assert r.json()["slot"] == "dinner" and r.json()["items"][0]["quantity"] == 3
    assert client.put(f"/v1/logs/{log_id}", json={"date": str(today()), "slot": "dinner",
                                                  "text": "aloo posto"},
                      headers=user).status_code == 422
    assert client.delete(f"/v1/logs/{log_id}", headers=user).status_code == 204
    assert client.delete(f"/v1/logs/{log_id}", headers=user).status_code == 404


def test_users_cannot_touch_each_others_logs(client: TestClient, user, auth) -> None:
    log_id = log(client, user, text="2 roti").json()["id"]
    other = auth()
    client.put("/v1/me", json={"name": "B", "age": 25, "gender": "female", "height_cm": 160,
                               "weight_kg": 60, "consent_terms": True,
                               "consent_disclaimer": True}, headers=other)
    assert client.delete(f"/v1/logs/{log_id}", headers=other).status_code == 404
    assert client.get(f"/v1/days/{today()}", headers=other).json()["logs"] == []


def test_day_summary(client: TestClient, user) -> None:
    client.post("/v1/goals", json={"type": "maintain"}, headers=user)
    log(client, user, slot="breakfast", text="1 plate poha, chai")
    log(client, user, text="2 roti, aloo posto")
    day = client.get(f"/v1/days/{today()}", headers=user).json()
    assert day["status"] == "partial"
    assert len(day["logs"]) == 2
    assert day["target_kcal"] == 2271
    assert day["target_protein_g"] == 90  # maintain: 1.0 g/kg x 90 kg
    assert day["total"]["kcal"] == pytest.approx(
        sum(lg["total"]["kcal"] for lg in day["logs"]), abs=1)


def test_food_search_and_estimate(client: TestClient, user) -> None:
    hits = client.get("/v1/foods/search", params={"q": "रोटी"}, headers=user).json()
    assert hits[0]["id"] == "roti" and "piece" in hits[0]["units"]
    est = client.post("/v1/meals/estimate", json={"text": "2 roti, aloo posto"},
                      headers=user).json()
    assert est["items"][0]["kcal"] == pytest.approx(161.6, abs=0.5)
    assert est["unresolved"][0]["text"] == "aloo posto"
    assert client.get("/v1/foods/search", params={"q": "roti"}).status_code == 401
