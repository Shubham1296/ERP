"""User administration, reference data and audit log."""
from fastapi import APIRouter, Depends, HTTPException, Query, Request, status
from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session

from app import audit
from app.database import get_db
from app.deps import get_current_user, require_permission
from app.models import AuditLog, Location, Role, Team, User, utcnow
from app.routers.auth import revoke_sessions
from app.schemas import AuditLogOut, Page, RefOut, RoleOut, UserCreate, UserOut, UserUpdate
from app.security import hash_password

router = APIRouter(tags=["users"])


def _escape_like(term: str) -> str:
    return term.replace("\\", "\\\\").replace("%", r"\%").replace("_", r"\_")


def _get_or_404(db: Session, user_id: int) -> User:
    user = db.get(User, user_id)
    if user is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "User not found")
    return user


def _can_see(viewer: User, target: User) -> bool:
    perms = set(viewer.permissions)
    if "users:read_all" in perms:
        return True
    return "users:read_team" in perms and (viewer.location_id, viewer.team_id) == (target.location_id, target.team_id)


def _check_refs(db: Session, role_id=None, location_id=None, team_id=None) -> None:
    for model, value, label in ((Role, role_id, "role"), (Location, location_id, "location"), (Team, team_id, "team")):
        if value is not None and db.get(model, value) is None:
            raise HTTPException(status.HTTP_422_UNPROCESSABLE_ENTITY, f"Unknown {label}")


# ---------- reference data ----------
@router.get("/meta/roles", response_model=list[RoleOut])
def roles(db: Session = Depends(get_db), _: User = Depends(get_current_user)):
    return db.scalars(select(Role).order_by(Role.id)).all()


@router.get("/meta/locations", response_model=list[RefOut])
def locations(db: Session = Depends(get_db), _: User = Depends(get_current_user)):
    return db.scalars(select(Location).where(Location.is_active).order_by(Location.code)).all()


@router.get("/meta/teams", response_model=list[RefOut])
def teams(db: Session = Depends(get_db), _: User = Depends(get_current_user)):
    return db.scalars(select(Team).where(Team.is_active).order_by(Team.code)).all()


# ---------- users ----------
@router.get("/users", response_model=Page)
def list_users(
    viewer: User = Depends(require_permission("users:read_all", "users:read_team")),
    db: Session = Depends(get_db),
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
    search: str | None = Query(None, max_length=100),
    role: str | None = None,
    location: str | None = None,
    team: str | None = None,
    status_: str | None = Query(None, alias="status", pattern="^(active|inactive|suspended)$"),
):
    stmt = select(User).join(Role).join(Location).join(Team)
    if "users:read_all" not in viewer.permissions:  # managers: own location + team only
        stmt = stmt.where(User.location_id == viewer.location_id, User.team_id == viewer.team_id)
    if search:
        like = f"%{_escape_like(search.lower())}%"
        stmt = stmt.where(
            or_(
                func.lower(User.email).like(like, escape="\\"),
                func.lower(User.first_name).like(like, escape="\\"),
                func.lower(User.last_name).like(like, escape="\\"),
            )
        )
    for column, value in ((Role.code, role), (Location.code, location), (Team.code, team), (User.status, status_)):
        if value:
            stmt = stmt.where(column == value)

    total = db.scalar(select(func.count()).select_from(stmt.subquery()))
    rows = db.scalars(stmt.order_by(User.id).offset((page - 1) * page_size).limit(page_size)).all()
    return Page(items=[UserOut.model_validate(u) for u in rows], total=total, page=page, page_size=page_size)


@router.get("/users/{user_id}", response_model=UserOut)
def get_user(user_id: int, viewer: User = Depends(require_permission("users:read_all", "users:read_team")), db: Session = Depends(get_db)):
    user = _get_or_404(db, user_id)
    if not _can_see(viewer, user):
        raise HTTPException(status.HTTP_404_NOT_FOUND, "User not found")  # don't reveal existence
    return user


@router.post("/users", response_model=UserOut, status_code=status.HTTP_201_CREATED)
def create_user(
    request: Request, body: UserCreate, admin: User = Depends(require_permission("users:manage", write=True)), db: Session = Depends(get_db)
):
    email = str(body.email).lower()
    if db.scalar(select(User.id).where(User.email == email)):
        raise HTTPException(status.HTTP_409_CONFLICT, "A user with this e-mail already exists")
    _check_refs(db, body.role_id, body.location_id, body.team_id)
    user = User(
        email=email,
        password_hash=hash_password(body.password),
        first_name=body.first_name,
        last_name=body.last_name,
        role_id=body.role_id,
        location_id=body.location_id,
        team_id=body.team_id,
        status=body.status,
    )
    db.add(user)
    db.flush()
    audit.record(db, "user_created", request=request, user=admin, details={"target_user_id": user.id, "target_email": email})
    db.commit()
    db.refresh(user)
    return user


@router.patch("/users/{user_id}", response_model=UserOut)
def update_user(
    user_id: int,
    request: Request,
    body: UserUpdate,
    admin: User = Depends(require_permission("users:manage", write=True)),
    db: Session = Depends(get_db),
):
    user = _get_or_404(db, user_id)
    changes = body.model_dump(exclude_unset=True, exclude_none=True)
    _check_refs(db, changes.get("role_id"), changes.get("location_id"), changes.get("team_id"))
    if user.id == admin.id and (
        changes.get("status", "active") != "active" or ("role_id" in changes and changes["role_id"] != admin.role_id)
    ):
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "You cannot deactivate or change the role of your own account")

    before = {k: getattr(user, k) for k in changes}
    for key, value in changes.items():
        setattr(user, key, value)
    if changes.get("status", "active") != "active":
        revoke_sessions(db, user.id)  # kick the user out immediately
    audit.record(
        db, "user_updated", request=request, user=admin, details={"target_user_id": user.id, "before": before, "after": changes}
    )
    db.commit()
    db.refresh(user)
    return user


@router.post("/users/{user_id}/unlock", response_model=UserOut)
def unlock_user(
    user_id: int, request: Request, admin: User = Depends(require_permission("users:manage", write=True)), db: Session = Depends(get_db)
):
    user = _get_or_404(db, user_id)
    user.failed_attempts, user.locked_until = 0, None
    audit.record(db, "user_unlocked", request=request, user=admin, details={"target_user_id": user.id})
    db.commit()
    return user


# ---------- audit ----------
@router.get("/audit-logs", response_model=Page)
def audit_logs(
    _: User = Depends(require_permission("audit:read")),
    db: Session = Depends(get_db),
    page: int = Query(1, ge=1),
    page_size: int = Query(25, ge=1, le=100),
    event_type: str | None = Query(None, max_length=48),
    success: bool | None = None,
):
    stmt = select(AuditLog)
    if event_type:
        stmt = stmt.where(AuditLog.event_type == event_type)
    if success is not None:
        stmt = stmt.where(AuditLog.success == success)
    total = db.scalar(select(func.count()).select_from(stmt.subquery()))
    rows = db.scalars(stmt.order_by(AuditLog.id.desc()).offset((page - 1) * page_size).limit(page_size)).all()
    return Page(items=[AuditLogOut.model_validate(r) for r in rows], total=total, page=page, page_size=page_size)
