"""Local development sign-in without Supabase. Off unless DEV_AUTH=true, and refused whenever
SUPABASE_URL is set, so a deployed API (which always has SUPABASE_URL) can never serve it."""

import time
import uuid
from typing import Annotated

import jwt
from fastapi import APIRouter, HTTPException, status
from pydantic import BaseModel, Field

from ..settings import settings

router = APIRouter(prefix="/v1/dev", tags=["dev"])

_NAMESPACE = uuid.UUID("6f1d2c1e-6a43-4c55-9a39-1f0b1c9d7e10")


class DevLoginIn(BaseModel):
    email: Annotated[str, Field(min_length=3, max_length=200)]


def dev_auth_enabled() -> bool:
    return settings.dev_auth and not settings.supabase_url and bool(settings.supabase_jwt_secret)


@router.post("/token")
def dev_token(body: DevLoginIn) -> dict[str, str]:
    if not dev_auth_enabled():
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Not Found")
    # The same email always maps to the same user, like a real sign-in.
    sub = uuid.uuid5(_NAMESPACE, body.email.strip().lower())
    now = int(time.time())
    token = jwt.encode({"sub": str(sub), "aud": settings.jwt_audience, "iat": now,
                        "exp": now + 12 * 3600, "email": body.email},
                       settings.supabase_jwt_secret, algorithm="HS256")
    return {"access_token": token, "user_id": str(sub)}
