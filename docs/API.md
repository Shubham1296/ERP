# API (interactive docs: http://localhost:3200/docs)

Base path `/api`. Auth = httpOnly cookie `access_token` set by login. **Every state-changing request must send `X-CSRF-Token`** (value is in the `csrf_token` cookie / login response). Errors: `{"detail": "..."}`; validation errors (422): `{"detail": "Validation failed", "errors": [{"field","message"}]}`.

| Method & path | Auth / permission | Notes |
|---|---|---|
| `POST /auth/login` | – (10/min/IP) | `{email,password}` → `{user, csrf_token}`. 401 bad creds (same body for unknown user), **423** locked (`Retry-After`), 403 inactive/suspended |
| `POST /auth/logout` | session + CSRF | 204, revokes session, clears cookies |
| `GET /auth/me` | session | current user incl. role/location/team/permissions |
| `PATCH /auth/me` | session + CSRF | `{first_name,last_name}` |
| `POST /auth/change-password` | session + CSRF | `{current_password,new_password}` → 204; other sessions revoked |
| `POST /auth/forgot-password` | – (5/min/IP) | always 202 (no account enumeration); queues e-mail |
| `POST /auth/reset-password` | – (5/min/IP) | `{token,new_password}`; token single-use, 30 min; revokes all sessions, clears lock |
| `GET /meta/roles` `/meta/locations` `/meta/teams` | session | reference data |
| `GET /users` | `users:read_all` or `users:read_team` | filters: `search, role, location, team, status, page, page_size(≤100)`; managers are auto-scoped to own location+team |
| `GET /users/{id}` | same | 404 if outside scope |
| `POST /users` | `users:manage` + CSRF | 201; 409 duplicate e-mail |
| `PATCH /users/{id}` | `users:manage` + CSRF | names, role/location/team, status; can't deactivate/re-role yourself; deactivation revokes sessions |
| `POST /users/{id}/unlock` | `users:manage` + CSRF | clears lockout |
| `GET /audit-logs` | `audit:read` | filters `event_type, success`, paginated, newest first |
| `GET /health` | – | DB ping |

Status codes: 200/201/204 success · 400 business rule · 401 unauthenticated · 403 forbidden / bad CSRF · 404 · 409 conflict · 422 validation · 423 locked · 429 rate limited.

Swagger "Try it out": log in via `POST /auth/login`, then for writes paste the returned `csrf_token` into the `X-CSRF-Token` header.
