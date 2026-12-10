import re
from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, EmailStr, Field, field_validator, model_validator

from app.security import password_problems

Status = Literal["active", "inactive", "suspended"]
# Letters (any script), spaces, hyphen, apostrophe, dot. Blocks markup characters at the door.
_NAME_RE = re.compile(r"^[^\W\d_][\w .'\-]*$", re.UNICODE)


def _clean_name(v: str) -> str:
    v = " ".join(v.split())
    if not 1 <= len(v) <= 64 or not _NAME_RE.match(v) or any(c in v for c in "<>&\"`=/\\"):
        raise ValueError("must be 1-64 characters: letters, spaces, hyphens, apostrophes")
    return v


class _Base(BaseModel):
    model_config = ConfigDict(from_attributes=True, str_strip_whitespace=True)


class RefOut(_Base):
    id: int
    code: str
    name: str


class RoleOut(RefOut):
    description: str = ""
    parent_id: int | None = None


class UserOut(_Base):
    id: int
    email: str
    first_name: str
    last_name: str
    status: Status
    role: RoleOut
    location: RefOut
    team: RefOut
    permissions: list[str]
    last_login_at: datetime | None
    password_changed_at: datetime
    created_at: datetime
    is_locked: bool = False


class Page(BaseModel):
    items: list
    total: int
    page: int
    page_size: int


# ---------- auth ----------
class LoginRequest(_Base):
    email: EmailStr
    password: str = Field(min_length=1, max_length=128)


class LoginResponse(BaseModel):
    user: UserOut
    csrf_token: str  # also set as a readable cookie; returned for API-docs / non-browser clients


class ForgotPasswordRequest(_Base):
    email: EmailStr


class _NewPassword(_Base):
    new_password: str = Field(max_length=128)

    @field_validator("new_password")
    @classmethod
    def _policy(cls, v: str) -> str:
        problems = password_problems(v)
        if problems:
            raise ValueError("Password needs " + ", ".join(problems))
        return v


class ResetPasswordRequest(_NewPassword):
    token: str = Field(min_length=10, max_length=200)


class ChangePasswordRequest(_NewPassword):
    current_password: str = Field(min_length=1, max_length=128)


class ProfileUpdate(_Base):
    first_name: str
    last_name: str

    _v = field_validator("first_name", "last_name")(lambda cls, v: _clean_name(v))


# ---------- users (admin) ----------
class UserCreate(_Base):
    email: EmailStr
    first_name: str
    last_name: str
    password: str = Field(max_length=128)
    role_id: int
    location_id: int
    team_id: int
    status: Status = "active"

    _v = field_validator("first_name", "last_name")(lambda cls, v: _clean_name(v))

    @model_validator(mode="after")
    def _policy(self):
        problems = password_problems(self.password, str(self.email))
        if problems:
            raise ValueError("Password needs " + ", ".join(problems))
        return self


class UserUpdate(_Base):
    first_name: str | None = None
    last_name: str | None = None
    role_id: int | None = None
    location_id: int | None = None
    team_id: int | None = None
    status: Status | None = None

    @field_validator("first_name", "last_name")
    @classmethod
    def _names(cls, v):
        return None if v is None else _clean_name(v)


class AuditLogOut(_Base):
    id: int
    created_at: datetime
    event_type: str
    success: bool
    user_id: int | None
    email: str | None
    ip_address: str | None
    details: dict | None
