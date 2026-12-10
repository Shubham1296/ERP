"""Authentication: login, logout, session info, password reset/change, own-profile update."""
import logging
from datetime import timedelta

from fastapi import APIRouter, Depends, HTTPException, Request, Response, status
from sqlalchemy import select, update
from sqlalchemy.orm import Session

from app import audit
from app.config import settings
from app.database import get_db
from app.deps import ACCESS_COOKIE, CSRF_COOKIE, csrf_protect, get_current_user
from app.models import PasswordResetToken, User, UserSession, aware, utcnow
from app.queue import EMAIL_QUEUE, publish
from app.ratelimit import limiter
from app.schemas import (
    ChangePasswordRequest,
    ForgotPasswordRequest,
    LoginRequest,
    LoginResponse,
    ProfileUpdate,
    ResetPasswordRequest,
    UserOut,
)
from app.security import (
    create_access_token,
    fake_verify,
    hash_password,
    hash_reset_token,
    needs_rehash,
    new_csrf_token,
    new_jti,
    new_reset_token,
    password_problems,
    verify_password,
)

log = logging.getLogger("erp.auth")
router = APIRouter(prefix="/auth", tags=["auth"])

INVALID_CREDENTIALS = "Invalid email or password"


def _set_cookies(response: Response, token: str, csrf: str, expires) -> None:
    max_age = settings.access_token_minutes * 60
    common = dict(max_age=max_age, secure=settings.cookie_secure, samesite=settings.cookie_samesite, path="/")
    # httpOnly: JavaScript (and therefore XSS) can never read the session token.
    response.set_cookie(ACCESS_COOKIE, token, httponly=True, **common)
    # Readable on purpose: the SPA mirrors it into the X-CSRF-Token header.
    response.set_cookie(CSRF_COOKIE, csrf, httponly=False, **common)


def _clear_cookies(response: Response) -> None:
    response.delete_cookie(ACCESS_COOKIE, path="/")
    response.delete_cookie(CSRF_COOKIE, path="/")


def revoke_sessions(db: Session, user_id: int, except_jti: str | None = None) -> None:
    stmt = update(UserSession).where(UserSession.user_id == user_id, UserSession.revoked_at.is_(None))
    if except_jti:
        stmt = stmt.where(UserSession.jti != except_jti)
    db.execute(stmt.values(revoked_at=utcnow()))


@router.post("/login", response_model=LoginResponse)
@limiter.limit(settings.login_rate_limit)
def login(request: Request, response: Response, body: LoginRequest, db: Session = Depends(get_db)):
    email = body.email.lower()
    user = db.scalar(select(User).where(User.email == email))

    if user is None:
        fake_verify(body.password)  # equalise timing with the real-user path
        audit.record(db, "login_failed", request=request, email=email, success=False, details={"reason": "unknown_user"})
        db.commit()
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, INVALID_CREDENTIALS)

    if user.is_locked:
        audit.record(db, "login_blocked", request=request, user=user, success=False, details={"reason": "locked"})
        db.commit()
        retry = int((aware(user.locked_until) - utcnow()).total_seconds()) + 1
        raise HTTPException(
            status.HTTP_423_LOCKED,
            "Account temporarily locked after too many failed attempts. Try again later or reset your password.",
            headers={"Retry-After": str(retry)},
        )

    if not verify_password(user.password_hash, body.password):
        user.failed_attempts += 1
        details = {"reason": "bad_password", "failed_attempts": user.failed_attempts}
        if user.failed_attempts >= settings.max_failed_attempts:
            user.locked_until = utcnow() + timedelta(minutes=settings.lockout_minutes)
            user.failed_attempts = 0
            audit.record(db, "account_locked", request=request, user=user, success=False, details={"minutes": settings.lockout_minutes})
        audit.record(db, "login_failed", request=request, user=user, success=False, details=details)
        db.commit()
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, INVALID_CREDENTIALS)

    # Credentials are correct from here on, so it's safe to tell the user why they can't enter.
    if user.status != "active":
        audit.record(db, "login_blocked", request=request, user=user, success=False, details={"reason": user.status})
        db.commit()
        raise HTTPException(status.HTTP_403_FORBIDDEN, f"Your account is {user.status}. Contact an administrator.")

    if needs_rehash(user.password_hash):
        user.password_hash = hash_password(body.password)
    user.failed_attempts = 0
    user.locked_until = None
    user.last_login_at = utcnow()

    jti, csrf = new_jti(), new_csrf_token()
    token, expires = create_access_token(user.id, jti, csrf)
    ua = request.headers.get("user-agent")
    db.add(
        UserSession(
            jti=jti,
            user_id=user.id,
            expires_at=expires,
            ip_address=audit.client_ip(request),
            user_agent=ua[:255] if ua else None,
        )
    )
    audit.record(db, "login_success", request=request, user=user)
    db.commit()

    _set_cookies(response, token, csrf, expires)
    return LoginResponse(user=UserOut.model_validate(user), csrf_token=csrf)


@router.post("/logout", status_code=status.HTTP_204_NO_CONTENT)
def logout(request: Request, response: Response, user: User = Depends(csrf_protect), db: Session = Depends(get_db)):
    session = db.get(UserSession, request.state.claims["jti"])
    if session and session.revoked_at is None:
        session.revoked_at = utcnow()
    audit.record(db, "logout", request=request, user=user)
    db.commit()
    _clear_cookies(response)


@router.get("/me", response_model=UserOut)
def me(user: User = Depends(get_current_user)):
    return user


@router.patch("/me", response_model=UserOut)
def update_profile(
    request: Request, body: ProfileUpdate, user: User = Depends(csrf_protect), db: Session = Depends(get_db)
):
    user.first_name, user.last_name = body.first_name, body.last_name
    audit.record(db, "profile_updated", request=request, user=user)
    db.commit()
    return user


@router.post("/change-password", status_code=status.HTTP_204_NO_CONTENT)
def change_password(
    request: Request, body: ChangePasswordRequest, user: User = Depends(csrf_protect), db: Session = Depends(get_db)
):
    if not verify_password(user.password_hash, body.current_password):
        audit.record(db, "password_change_failed", request=request, user=user, success=False)
        db.commit()
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "Current password is incorrect")
    if body.new_password == body.current_password:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "New password must differ from the current password")
    problems = password_problems(body.new_password, user.email)
    if problems:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_ENTITY, "Password needs " + ", ".join(problems))

    user.password_hash = hash_password(body.new_password)
    user.password_changed_at = utcnow()
    revoke_sessions(db, user.id, except_jti=request.state.claims["jti"])  # sign out other devices
    audit.record(db, "password_changed", request=request, user=user)
    db.commit()
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.post("/forgot-password", status_code=status.HTTP_202_ACCEPTED)
@limiter.limit(settings.forgot_rate_limit)
def forgot_password(request: Request, body: ForgotPasswordRequest, db: Session = Depends(get_db)):
    """Always answers 202 with the same body so it can't be used to discover accounts."""
    email = body.email.lower()
    user = db.scalar(select(User).where(User.email == email))
    if user is not None and user.status == "active":
        raw, token_hash = new_reset_token()
        db.add(
            PasswordResetToken(
                user_id=user.id, token_hash=token_hash, expires_at=utcnow() + timedelta(minutes=settings.reset_token_minutes)
            )
        )
        audit.record(db, "password_reset_requested", request=request, user=user)
        db.commit()
        # E-mail delivery is slow/flaky, so it's handed to the worker through RabbitMQ.
        sent = publish(
            EMAIL_QUEUE,
            {
                "to": user.email,
                "template": "password_reset",
                "name": user.first_name,
                "link": f"{settings.frontend_url}/reset-password?token={raw}",
                "expires_minutes": settings.reset_token_minutes,
            },
        )
        if not sent:
            log.error("Reset e-mail for user %s could not be queued", user.id)
    else:
        audit.record(db, "password_reset_requested", request=request, email=email, success=False, details={"reason": "no_active_user"})
        db.commit()
    return {"detail": "If that e-mail is registered, a reset link has been sent."}


@router.post("/reset-password")
@limiter.limit(settings.forgot_rate_limit)
def reset_password(request: Request, body: ResetPasswordRequest, db: Session = Depends(get_db)):
    record = db.scalar(select(PasswordResetToken).where(PasswordResetToken.token_hash == hash_reset_token(body.token)))
    if record is None or record.used_at is not None or aware(record.expires_at) <= utcnow():
        audit.record(db, "password_reset_failed", request=request, success=False, details={"reason": "invalid_token"})
        db.commit()
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "This reset link is invalid or has expired")

    user = db.get(User, record.user_id)
    problems = password_problems(body.new_password, user.email)
    if problems:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_ENTITY, "Password needs " + ", ".join(problems))

    user.password_hash = hash_password(body.new_password)
    user.password_changed_at = utcnow()
    user.failed_attempts = 0
    user.locked_until = None
    record.used_at = utcnow()
    revoke_sessions(db, user.id)
    audit.record(db, "password_reset", request=request, user=user)
    db.commit()
    return {"detail": "Password updated. You can now sign in."}
