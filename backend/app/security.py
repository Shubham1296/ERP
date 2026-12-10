"""Password hashing/policy, JWT helpers, reset-token helpers."""
import hashlib
import re
import secrets
import uuid
from datetime import timedelta

import jwt
from argon2 import PasswordHasher
from argon2.exceptions import InvalidHashError, VerificationError

from app.config import settings
from app.models import utcnow

# Argon2id with per-hash random salt (defaults are OWASP-acceptable).
_hasher = PasswordHasher()
# Verified against when the e-mail is unknown, so response time doesn't reveal which accounts exist.
_DUMMY_HASH = _hasher.hash("timing-equalisation-dummy")

JWT_ALG = "HS256"


def hash_password(password: str) -> str:
    return _hasher.hash(password)


def verify_password(password_hash: str, password: str) -> bool:
    try:
        return _hasher.verify(password_hash, password)
    except (VerificationError, InvalidHashError):
        return False


def needs_rehash(password_hash: str) -> bool:
    return _hasher.check_needs_rehash(password_hash)


def fake_verify(password: str) -> None:
    verify_password(_DUMMY_HASH, password)


def password_problems(password: str, email: str | None = None) -> list[str]:
    """Password policy. Returns human-readable problems (empty list == OK)."""
    problems = []
    if len(password) < 10:
        problems.append("at least 10 characters")
    if len(password) > 128:
        problems.append("at most 128 characters")
    if not re.search(r"[a-z]", password):
        problems.append("a lowercase letter")
    if not re.search(r"[A-Z]", password):
        problems.append("an uppercase letter")
    if not re.search(r"\d", password):
        problems.append("a digit")
    if not re.search(r"[^A-Za-z0-9]", password):
        problems.append("a special character")
    if email:
        local = email.split("@")[0].lower()
        if len(local) >= 4 and local in password.lower():
            problems.append("must not contain your e-mail name")
    return problems


def create_access_token(user_id: int, jti: str, csrf: str) -> tuple[str, "object"]:
    expires = utcnow() + timedelta(minutes=settings.access_token_minutes)
    token = jwt.encode(
        {"sub": str(user_id), "jti": jti, "csrf": csrf, "exp": expires, "iat": utcnow()},
        settings.secret_key,
        algorithm=JWT_ALG,
    )
    return token, expires


def decode_access_token(token: str) -> dict:
    return jwt.decode(token, settings.secret_key, algorithms=[JWT_ALG], options={"require": ["exp", "sub", "jti"]})


def new_jti() -> str:
    return uuid.uuid4().hex


def new_csrf_token() -> str:
    return secrets.token_urlsafe(32)


def new_reset_token() -> tuple[str, str]:
    """Returns (raw_token, sha256_hex)."""
    raw = secrets.token_urlsafe(32)
    return raw, hash_reset_token(raw)


def hash_reset_token(raw: str) -> str:
    return hashlib.sha256(raw.encode()).hexdigest()
