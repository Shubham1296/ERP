# Database schema (PostgreSQL 16, managed by Alembic – `backend/alembic/versions/0001_initial_schema.py`)

```
permissions ─┐                 ┌─ locations
             ├─< role_permissions >─ roles ─┐        ┌─ teams
                                  ▲ parent_id (self FK: inherits)    │
                                  │                                  │
                              users >────────────────────────────────┘
                              │  (role_id, location_id, team_id)
              ┌───────────────┼──────────────────┐
           sessions   password_reset_tokens   audit_logs (user_id nullable, SET NULL)
```

| Table | Purpose / key columns |
|---|---|
| `roles` | `code` (unique), `name`, `parent_id` → role whose permissions it **inherits** (admin → manager → user) |
| `permissions` | `code` like `users:manage`; `role_permissions` is the M:N link |
| `locations`, `teams` | `code` (unique), `name`, `is_active`. Data rows ⇒ new ones need no code/migration |
| `users` | `email` (unique, lower-case), `password_hash` (Argon2id, salted), names, FKs to role/location/team, `status` (`active|inactive|suspended`), `failed_attempts`, `locked_until`, `last_login_at`, `password_changed_at`, timestamps. Index `(location_id, team_id)` serves manager-scope queries |
| `sessions` | one row per issued JWT (`jti` PK): `expires_at`, `revoked_at`, IP, UA – enables real logout / forced sign-out |
| `password_reset_tokens` | **SHA-256 of the token only**, `expires_at`, `used_at` (single use) |
| `audit_logs` | append-only: `event_type`, `success`, `user_id`, `email` (kept for unknown users), `ip_address`, `user_agent`, `details` (JSONB). Indexed on time, type, user |

Normalisation: 3NF – role/location/team attributes live once in their own tables; permissions are not duplicated per user.

Audit event types: `login_success`, `login_failed`, `login_blocked`, `account_locked`, `logout`, `password_changed`, `password_change_failed`, `password_reset_requested`, `password_reset`, `password_reset_failed`, `profile_updated`, `user_created`, `user_updated`, `user_unlocked`.

Inspect it in pgAdmin (http://localhost:5050) – the server is pre-registered.
