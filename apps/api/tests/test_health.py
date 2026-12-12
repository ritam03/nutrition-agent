from fastapi.testclient import TestClient
from nutrition_api.main import app
from nutrition_engine import FORMULA_VERSION


def test_health() -> None:
    response = TestClient(app).get("/health")
    assert response.status_code == 200
    assert response.json() == {"status": "ok", "engine_version": FORMULA_VERSION}
