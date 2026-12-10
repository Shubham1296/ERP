"""Idempotent seed: reference data always, demo users when SEED_DEMO_DATA=true.

Run:  python -m app.seed
Adding a role/location/team later = one more row here (or an INSERT) - no schema change.
"""
import logging

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.config import settings
from app.database import SessionLocal
from app.models import Location, Permission, Role, Team, User
from app.security import hash_password

log = logging.getLogger("erp.seed")

PERMISSIONS = {
    "dashboard:view": "View own dashboard",
    "profile:manage": "Edit own profile and password",
    "users:read_team": "View users in own location and team",
    "users:read_all": "View all users",
    "users:manage": "Create, edit, suspend and unlock users",
    "audit:read": "View the security audit log",
}

# code, name, description, parent (inherits its permissions), own permissions
ROLES = [
    ("user", "User", "Standard user", None, ["dashboard:view", "profile:manage"]),
    ("manager", "Manager", "Team manager", "user", ["users:read_team"]),
    ("admin", "Admin", "System administrator", "manager", ["users:read_all", "users:manage", "audit:read"]),
]

LOCATIONS = [("US", "United States"), ("IN", "India"), ("EU", "Europe"), ("AU", "Australia")]
TEAMS = [("AR", "Accounts Receivable"), ("EPA", "Environmental Protection Agency"), ("PRI", "Priority Team")]


def seed_reference_data(db: Session) -> None:
    perms = {}
    for code, desc in PERMISSIONS.items():
        perms[code] = db.scalar(select(Permission).where(Permission.code == code)) or Permission(code=code, description=desc)
        db.add(perms[code])
    roles: dict[str, Role] = {}
    for code, name, desc, parent, own in ROLES:
        role = db.scalar(select(Role).where(Role.code == code)) or Role(code=code, name=name, description=desc)
        role.parent = roles[parent] if parent else None
        role.permissions = [perms[p] for p in own]
        db.add(role)
        roles[code] = role
    for code, name in LOCATIONS:
        if not db.scalar(select(Location).where(Location.code == code)):
            db.add(Location(code=code, name=name))
    for code, name in TEAMS:
        if not db.scalar(select(Team).where(Team.code == code)):
            db.add(Team(code=code, name=name))
    db.commit()


def seed_demo_users(db: Session) -> None:
    roles = {r.code: r for r in db.scalars(select(Role))}
    locations = {l.code: l for l in db.scalars(select(Location))}
    teams = {t.code: t for t in db.scalars(select(Team))}
    password_hash = hash_password(settings.demo_password)  # one hash: demo accounts share a password

    def ensure(email, first, last, role, loc, team):
        if db.scalar(select(User.id).where(User.email == email)):
            return
        db.add(
            User(
                email=email, password_hash=password_hash, first_name=first, last_name=last,
                role_id=roles[role].id, location_id=locations[loc].id, team_id=teams[team].id,
            )
        )

    ensure(settings.admin_email, "Ada", "Admin", "admin", "US", "PRI")
    # One manager and one user for every location x team combination.
    for loc in locations:
        for team in teams:
            ensure(f"manager.{loc.lower()}.{team.lower()}@example.com", "Morgan", f"{loc}-{team}", "manager", loc, team)
            ensure(f"user.{loc.lower()}.{team.lower()}@example.com", "Uma", f"{loc}-{team}", "user", loc, team)
    db.commit()


def main() -> None:
    logging.basicConfig(level=logging.INFO)
    with SessionLocal() as db:
        seed_reference_data(db)
        if settings.seed_demo_data:
            seed_demo_users(db)
            log.info("Demo data ready (admin: %s)", settings.admin_email)


if __name__ == "__main__":
    main()
