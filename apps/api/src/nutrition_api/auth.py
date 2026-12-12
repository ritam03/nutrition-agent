"""Verify Supabase access tokens (email OTP sign-in happens in the web app via Supabase).

Production: asymmetric keys from SUPABASE_URL/auth/v1/.well-known/jwks.json.
Local dev and tests: the HS256 SUPABASE_JWT_SECRET.
"""

import uuid
from dataclasses import dataclass
from functools import lru_cache

import jwt
from fastapi import Depends, HTTPException, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer

from .settings import settings

_bearer = HTTPBearer(auto_error=False)


@dataclass(frozen=True)
class CurrentUser:
    id: uuid.UUID


@lru_cache
def _jwks_client() -> jwt.PyJWKClient:
    return jwt.PyJWKClient(f"{settings.supabase_url.rstrip('/')}/auth/v1/.well-known/jwks.json")


def decode_token(token: str) -> dict:
    options = {"require": ["exp", "sub", "aud"]}
    header = jwt.get_unverified_header(token)
    if header.get("alg") == "HS256":
        if not settings.supabase_jwt_secret:
            raise jwt.InvalidTokenError("HS256 tokens are not accepted here")
        return jwt.decode(token, settings.supabase_jwt_secret, algorithms=["HS256"],
                          audience=settings.jwt_audience, options=options)
    if not settings.supabase_url:
        raise jwt.InvalidTokenError("no signing keys configured")
    key = _jwks_client().get_signing_key_from_jwt(token).key
    return jwt.decode(token, key, algorithms=["ES256", "RS256"],
                      audience=settings.jwt_audience, options=options)


def current_user(
    creds: HTTPAuthorizationCredentials | None = Depends(_bearer),
) -> CurrentUser:
    if creds is None:
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "sign in required",
                            headers={"WWW-Authenticate": "Bearer"})
    try:
        claims = decode_token(creds.credentials)
        return CurrentUser(uuid.UUID(claims["sub"]))
    except (jwt.PyJWTError, ValueError) as err:
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "invalid or expired token",
                            headers={"WWW-Authenticate": "Bearer"}) from err
