from sqlalchemy import select

from app.database import SessionLocal
from app.models import AuditLog, User
from tests.conftest import PASSWORD, login, login_as

ADMIN = "admin@example.com"
USER = "user.us.ar@example.com"


def test_login_success_sets_httponly_cookie_and_returns_details(client):
    r = login(client, USER)
    assert r.status_code == 200
    body = r.json()["user"]
    assert body["role"]["code"] == "user" and body["location"]["code"] == "US" and body["team"]["code"] == "AR"
    assert "password_hash" not in body
    set_cookie = r.headers.get_list("set-cookie")
    assert any(c.startswith("access_token=") and "HttpOnly" in c for c in set_cookie)
    assert client.get("/api/auth/me").json()["email"] == USER


def test_wrong_password_and_unknown_user_look_identical(client):
    a = login(client, USER, "Wrong@Pass123!")
    b = login(client, "nobody@example.com", "Wrong@Pass123!")
    assert a.status_code == b.status_code == 401
    assert a.json() == b.json()


def test_lockout_after_five_failures_then_blocks_correct_password(client):
    for _ in range(5):
        assert login(client, USER, "Wrong@Pass123!").status_code == 401
    r = login(client, USER)  # correct password, but locked
    assert r.status_code == 423 and "Retry-After" in r.headers
    with SessionLocal() as db:
        events = {e for (e,) in db.execute(select(AuditLog.event_type))}
    assert {"login_failed", "account_locked", "login_blocked"} <= events


def test_admin_can_unlock(client):
    for _ in range(5):
        login(client, USER, "bad")
    csrf = login_as(client, ADMIN)
    with SessionLocal() as db:
        uid = db.scalar(select(User.id).where(User.email == USER))
    assert client.post(f"/api/users/{uid}/unlock", headers=csrf).status_code == 200
    client.cookies.clear()
    assert login(client, USER).status_code == 200


def test_logout_requires_csrf_and_revokes_session(client):
    csrf = login_as(client, USER)
    assert client.post("/api/auth/logout").status_code == 403  # no CSRF header
    assert client.post("/api/auth/logout", headers={"X-CSRF-Token": "forged"}).status_code == 403
    assert client.post("/api/auth/logout", headers=csrf).status_code == 204
    assert client.get("/api/auth/me").status_code == 401


def test_revoked_token_is_rejected_even_if_cookie_replayed(client):
    csrf = login_as(client, USER)
    stolen = client.cookies.get("access_token")
    client.post("/api/auth/logout", headers=csrf)
    client.cookies.set("access_token", stolen)
    assert client.get("/api/auth/me").status_code == 401


def test_inactive_user_cannot_login_and_is_kicked_out(client):
    user_client = client
    login_as(user_client, USER)
    from fastapi.testclient import TestClient
    from app.main import app

    admin = TestClient(app)
    csrf = login_as(admin, ADMIN)
    with SessionLocal() as db:
        uid = db.scalar(select(User.id).where(User.email == USER))
    r = admin.patch(f"/api/users/{uid}", json={"status": "inactive"}, headers=csrf)
    assert r.status_code == 200
    assert user_client.get("/api/auth/me").status_code == 401  # existing session dead
    r = login(TestClient(app), USER)
    assert r.status_code == 403 and "inactive" in r.json()["detail"]


def test_forgot_and_reset_password_flow(client, sent):
    r = client.post("/api/auth/forgot-password", json={"email": USER})
    unknown = client.post("/api/auth/forgot-password", json={"email": "ghost@example.com"})
    assert r.status_code == unknown.status_code == 202 and r.json() == unknown.json()
    assert len(sent) == 1  # nothing queued for the unknown address
    token = sent[0]["link"].split("token=")[1]

    weak = client.post("/api/auth/reset-password", json={"token": token, "new_password": "short"})
    assert weak.status_code == 422
    ok = client.post("/api/auth/reset-password", json={"token": token, "new_password": "Brand#New123pass"})
    assert ok.status_code == 200
    assert client.post("/api/auth/reset-password", json={"token": token, "new_password": "Another#Pass123"}).status_code == 400  # single use
    assert login(client, USER).status_code == 401
    assert login(client, USER, "Brand#New123pass").status_code == 200


def test_change_password(client):
    csrf = login_as(client, USER)
    bad = client.post("/api/auth/change-password", json={"current_password": "nope", "new_password": "Brand#New123pass"}, headers=csrf)
    assert bad.status_code == 400
    ok = client.post("/api/auth/change-password", json={"current_password": PASSWORD, "new_password": "Brand#New123pass"}, headers=csrf)
    assert ok.status_code == 204
    assert client.get("/api/auth/me").status_code == 200  # current session survives


def test_profile_update_validates_names(client):
    csrf = login_as(client, USER)
    assert client.patch("/api/auth/me", json={"first_name": "<script>", "last_name": "X"}, headers=csrf).status_code == 422
    r = client.patch("/api/auth/me", json={"first_name": "  Anne-Marie ", "last_name": "O'Neil"}, headers=csrf)
    assert r.status_code == 200 and r.json()["first_name"] == "Anne-Marie"


def test_validation_errors_are_field_level(client):
    r = client.post("/api/auth/login", json={"email": "not-an-email", "password": "x"})
    assert r.status_code == 422
    assert r.json()["errors"][0]["field"] == "email"
