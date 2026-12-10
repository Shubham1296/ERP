"""Authentication / authorization / CSRF dependencies."""
import hmac

import jwt
from fastapi import Depends, HTTPException, Request, status
from sqlalchemy.orm import Session

from app.database import get_db
from app.models import User, UserSession, aware, utcnow
from app.security import decode_access_token

ACCESS_COOKIE = "access_token"
CSRF_COOKIE = "csrf_token"
CSRF_HEADER = "X-CSRF-Token"


def _unauthorized(msg: str = "Not authenticated") -> HTTPException:
    return HTTPException(status.HTTP_401_UNAUTHORIZED, msg)


def get_current_user(request: Request, db: Session = Depends(get_db)) -> User:
    token = request.cookies.get(ACCESS_COOKIE)
    if not token:
        raise _unauthorized()
    try:
        claims = decode_access_token(token)
    except jwt.PyJWTError:
        raise _unauthorized("Session expired or invalid")

    session = db.get(UserSession, claims["jti"])
    if session is None or session.revoked_at is not None or aware(session.expires_at) <= utcnow():
        raise _unauthorized("Session expired or invalid")
    user = db.get(User, int(claims["sub"]))
    if user is None or user.status != "active":
        raise _unauthorized("Session expired or invalid")

    request.state.claims = claims
    return user


def _check_csrf(request: Request) -> None:
    """Synchroniser-token check: the X-CSRF-Token header must equal the `csrf` claim
    inside the (httpOnly, signed) access token. A cross-site form/script cannot read it."""
    sent = request.headers.get(CSRF_HEADER, "")
    expected = request.state.claims.get("csrf", "")
    if not sent or not hmac.compare_digest(sent, expected):
        raise HTTPException(status.HTTP_403_FORBIDDEN, "Invalid or missing CSRF token")


def csrf_protect(request: Request, user: User = Depends(get_current_user)) -> User:
    _check_csrf(request)
    return user


def require_permission(*perms: str, write: bool = False):
    """Dependency factory: user must hold at least one of `perms`. `write=True` also enforces CSRF."""

    def dependency(request: Request, user: User = Depends(get_current_user)) -> User:
        if write:
            _check_csrf(request)
        if not set(perms) & set(user.permissions):
            raise HTTPException(status.HTTP_403_FORBIDDEN, "You do not have permission to perform this action")
        return user

    return dependency
