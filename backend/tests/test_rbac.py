from tests.conftest import login_as

from app.security import password_problems


def test_unauthenticated_requests_are_rejected(client):
    for path in ("/api/auth/me", "/api/users", "/api/audit-logs", "/api/meta/roles"):
        assert client.get(path).status_code == 401


def test_plain_user_cannot_list_users_or_audit(client):
    login_as(client, "user.us.ar@example.com")
    assert client.get("/api/users").status_code == 403
    assert client.get("/api/audit-logs").status_code == 403


def test_manager_sees_only_own_location_and_team(client):
    login_as(client, "manager.in.epa@example.com")
    data = client.get("/api/users").json()
    assert data["total"] == 2  # the manager and the user of IN/EPA
    assert {(u["location"]["code"], u["team"]["code"]) for u in data["items"]} == {("IN", "EPA")}
    other = client.get("/api/users", params={"location": "US"}).json()
    assert other["total"] == 0
    assert client.get("/api/users/1").status_code == 404  # admin is out of scope; existence not revealed


def test_manager_cannot_write(client):
    csrf = login_as(client, "manager.in.epa@example.com")
    assert client.patch("/api/users/1", json={"status": "inactive"}, headers=csrf).status_code == 403


def test_admin_sees_everyone_and_audit_log(client):
    login_as(client, "admin@example.com")
    assert client.get("/api/users", params={"page_size": 100}).json()["total"] == 25  # 12 managers + 12 users + admin
    assert client.get("/api/audit-logs").json()["total"] >= 1


def test_search_is_safe_against_injection_and_wildcards(client):
    login_as(client, "admin@example.com")
    assert client.get("/api/users", params={"search": "'; DROP TABLE users;--"}).json()["total"] == 0
    assert client.get("/api/users", params={"search": "%"}).json()["total"] == 0  # % is literal, not a wildcard
    assert client.get("/api/users", params={"search": "uma"}).json()["total"] == 12


def test_admin_create_user_and_cannot_self_deactivate(client):
    csrf = login_as(client, "admin@example.com")
    payload = dict(email="New.Person@example.com", first_name="New", last_name="Person", password="Str0ng#Passw0rd",
                   role_id=1, location_id=1, team_id=1)
    r = client.post("/api/users", json=payload, headers=csrf)
    assert r.status_code == 201 and r.json()["email"] == "new.person@example.com"
    assert client.post("/api/users", json=payload, headers=csrf).status_code == 409
    assert client.post("/api/users", json={**payload, "email": "x@example.com", "password": "weak"}, headers=csrf).status_code == 422
    admin_id = client.get("/api/auth/me").json()["id"]
    assert client.patch(f"/api/users/{admin_id}", json={"status": "suspended"}, headers=csrf).status_code == 400


def test_role_hierarchy_inherits_permissions(client):
    login_as(client, "admin@example.com")
    perms = set(client.get("/api/auth/me").json()["permissions"])
    assert {"dashboard:view", "users:read_team", "users:read_all", "users:manage", "audit:read"} <= perms


def test_password_policy():
    assert password_problems("Str0ng#Passw0rd") == []
    assert len(password_problems("password")) >= 3
    assert "must not contain your e-mail name" in password_problems("Janedoe#12345", "janedoe@example.com")
