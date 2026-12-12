"""API tests run against a real Postgres (CI service, or the docker compose db locally).

A separate database (nutrition_test) is migrated once per session; each test runs inside a
transaction that is rolled back, so tests never see each other's rows.
"""

import os
import time
import uuid
from collections.abc import Callable, Iterator
from pathlib import Path

import jwt
import pytest
from alembic import command
from alembic.config import Config
from fastapi.testclient import TestClient
from nutrition_api.db import get_session
from nutrition_api.main import app
from nutrition_api.settings import settings
from sqlalchemy import create_engine, text
from sqlalchemy.engine import make_url
from sqlalchemy.orm import Session

API_DIR = Path(__file__).resolve().parents[1]
TEST_SECRET = "test-secret-at-least-32-bytes-long!!"
TEST_DB_URL = os.environ.get(
    "TEST_DATABASE_URL",
    settings.database_url.rsplit("/", 1)[0] + "/nutrition_test",
)


def alembic_config(url: str) -> Config:
    cfg = Config(str(API_DIR / "alembic.ini"))
    cfg.set_main_option("sqlalchemy.url", url.replace("%", "%%"))
    return cfg


def _ensure_database(url: str) -> None:
    target = make_url(url)
    admin = create_engine(target.set(database="postgres"), isolation_level="AUTOCOMMIT")
    with admin.connect() as conn:
        exists = conn.scalar(text("select 1 from pg_database where datname = :n"),
                             {"n": target.database})
        if not exists:
            conn.execute(text(f'create database "{target.database}"'))
    admin.dispose()


@pytest.fixture(scope="session")
def db_engine():
    _ensure_database(TEST_DB_URL)
    cfg = alembic_config(TEST_DB_URL)
    command.downgrade(cfg, "base")
    command.upgrade(cfg, "head")
    engine = create_engine(TEST_DB_URL)
    yield engine
    engine.dispose()


@pytest.fixture
def session(db_engine) -> Iterator[Session]:
    conn = db_engine.connect()
    outer = conn.begin()
    s = Session(bind=conn, join_transaction_mode="create_savepoint",
                expire_on_commit=False)
    yield s
    s.close()
    outer.rollback()
    conn.close()


@pytest.fixture
def client(session: Session, monkeypatch: pytest.MonkeyPatch) -> Iterator[TestClient]:
    monkeypatch.setattr(settings, "supabase_jwt_secret", TEST_SECRET)
    app.dependency_overrides[get_session] = lambda: session
    yield TestClient(app)
    app.dependency_overrides.clear()


def make_token(sub: uuid.UUID | str, *, secret: str = TEST_SECRET, aud: str = "authenticated",
               exp_in: int = 3600) -> str:
    claims = {"sub": str(sub), "aud": aud, "exp": int(time.time()) + exp_in,
              "role": "authenticated"}
    return jwt.encode(claims, secret, algorithm="HS256")


@pytest.fixture
def auth() -> Callable[[uuid.UUID | None], dict[str, str]]:
    def headers(user_id: uuid.UUID | None = None) -> dict[str, str]:
        return {"Authorization": f"Bearer {make_token(user_id or uuid.uuid4())}"}
    return headers


FORM = {
    "name": "Test User", "age": 30, "gender": "male", "height_cm": 182, "weight_kg": 90,
    "language": "en", "consent_terms": True, "consent_disclaimer": True,
}


@pytest.fixture
def user(client: TestClient, auth) -> dict[str, str]:
    """A signed-up user (the engine-doc persona); returns their auth headers."""
    headers = auth(uuid.uuid4())
    response = client.put("/v1/me", json=FORM, headers=headers)
    assert response.status_code == 200, response.text
    return headers
