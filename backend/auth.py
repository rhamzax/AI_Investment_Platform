"""Who is calling: checks the Supabase access token (docs/design/M0-1.md section 2)."""
import os
import uuid
from dataclasses import dataclass
from typing import Annotated

import jwt
from fastapi import Depends, Header, HTTPException
from jwt import PyJWKClient, PyJWKClientConnectionError

ALGORITHMS = ["ES256", "RS256"]  # asymmetric only: an HS256 token must never verify against a public key

_jwks: PyJWKClient | None = None  # created on first use, then it caches the keys


@dataclass(frozen=True)
class CurrentUser:
    id: str  # auth.users.id (JWT "sub")
    is_owner: bool  # JWT app_metadata.is_owner


def _client(base: str) -> PyJWKClient:
    global _jwks
    if _jwks is None:
        _jwks = PyJWKClient(os.environ.get("SUPABASE_JWKS_URL") or f"{base}/auth/v1/.well-known/jwks.json")
    return _jwks


def _unauthorized(detail: str, bearer: bool = False) -> HTTPException:
    return HTTPException(401, detail, headers={"WWW-Authenticate": "Bearer"} if bearer else None)


def get_current_user(authorization: Annotated[str | None, Header()] = None) -> CurrentUser:
    scheme, _, token = (authorization or "").partition(" ")
    if scheme.lower() != "bearer" or not token.strip():
        raise _unauthorized("Not signed in", bearer=True)
    token = token.strip()
    base = os.environ.get("SUPABASE_URL", "").rstrip("/")
    if not base:
        raise HTTPException(503, "Auth unavailable")
    bad = _unauthorized("Invalid or expired token", bearer=True)
    try:
        if jwt.get_unverified_header(token).get("alg") not in ALGORITHMS:
            raise bad  # decided before any key is fetched
        key = _client(base).get_signing_key_from_jwt(token).key
        claims = jwt.decode(token, key, algorithms=ALGORITHMS, audience="authenticated",
                            issuer=f"{base}/auth/v1", options={"require": ["exp", "sub"]})
        user_id = str(uuid.UUID(str(claims["sub"])))
    except HTTPException:
        raise
    except PyJWKClientConnectionError:
        raise HTTPException(503, "Auth unavailable") from None
    except (jwt.PyJWTError, ValueError):
        raise bad from None
    if claims.get("is_anonymous") is True:
        raise bad
    app_metadata = claims.get("app_metadata")
    return CurrentUser(user_id, isinstance(app_metadata, dict) and app_metadata.get("is_owner") is True)


def require_owner(user: Annotated[CurrentUser, Depends(get_current_user)]) -> CurrentUser:
    if not user.is_owner:
        raise HTTPException(403, "Owner only")
    return user
