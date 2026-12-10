from fastapi import Request
from sqlalchemy.orm import Session

from app.models import AuditLog, User


def client_ip(request: Request | None) -> str | None:
    return request.client.host if request is not None and request.client else None


def record(
    db: Session,
    event_type: str,
    *,
    request: Request | None = None,
    user: User | None = None,
    email: str | None = None,
    success: bool = True,
    details: dict | None = None,
) -> None:
    """Stage an audit row on the caller's session. The caller commits, so the audit
    row and the state change it describes (e.g. failed-attempt counter) are atomic."""
    ua = request.headers.get("user-agent") if request is not None else None
    db.add(
        AuditLog(
            event_type=event_type,
            success=success,
            user_id=user.id if user else None,
            email=(user.email if user else email),
            ip_address=client_ip(request),
            user_agent=ua[:255] if ua else None,
            details=details,
        )
    )
