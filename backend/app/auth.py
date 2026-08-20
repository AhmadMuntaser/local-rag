"""Single-user, session-cookie authentication.

Verifies a submitted password against ``APP_PASSWORD`` (constant-time compare),
issues a signed session token via ``itsdangerous``, and exposes a FastAPI
dependency that guards protected routes. No custom decorators.
"""

from __future__ import annotations

import secrets

from fastapi import HTTPException, Request, Response, status
from itsdangerous import BadSignature, SignatureExpired, URLSafeTimedSerializer

from .config import settings

COOKIE_NAME = "rag_session"
_MAX_AGE_SECONDS = 60 * 60 * 24 * 7  # 7 days
_SALT = "rag-session-v1"


def _serializer() -> URLSafeTimedSerializer:
    return URLSafeTimedSerializer(settings.session_secret, salt=_SALT)


def verify_password(password: str) -> bool:
    """Constant-time comparison against the configured password."""
    return secrets.compare_digest(password or "", settings.app_password or "")


def issue_token() -> str:
    """Create a signed session token."""
    return _serializer().dumps({"sub": "single-user"})


def validate_token(token: str | None) -> bool:
    """Return True if the token is a valid, non-expired session token."""
    if not token:
        return False
    try:
        _serializer().loads(token, max_age=_MAX_AGE_SECONDS)
        return True
    except (BadSignature, SignatureExpired):
        return False


def login(response: Response, password: str) -> bool:
    """Verify ``password`` and, on success, set the session cookie."""
    if not verify_password(password):
        return False
    token = issue_token()
    response.set_cookie(
        key=COOKIE_NAME,
        value=token,
        max_age=_MAX_AGE_SECONDS,
        httponly=True,
        samesite="lax",
        secure=False,  # localhost / http
        path="/",
    )
    return True


def logout(response: Response) -> None:
    """Clear the session cookie."""
    response.delete_cookie(key=COOKIE_NAME, path="/")


def is_authenticated(request: Request) -> bool:
    """Whether the request carries a valid session cookie."""
    return validate_token(request.cookies.get(COOKIE_NAME))


def require_session(request: Request) -> None:
    """FastAPI dependency: raise 401 unless a valid session cookie is present."""
    if not is_authenticated(request):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="authentication required",
        )
