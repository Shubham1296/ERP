# Manual test scenarios (automated equivalents live in `backend/tests/`)

| # | Scenario | Steps | Expected |
|---|---|---|---|
| 1 | Admin login | `admin@example.com` / `Demo@Pass123!` | dashboard with all details; nav: Dashboard, Users, Audit log, My profile |
| 2 | Manager scope | `manager.in.epa@example.com` → Users | only the 2 users of IN·EPA; read-only (no New user / status controls); no Audit log link |
| 3 | User view | `user.eu.pri@example.com` | dashboard only + profile; visiting `/users` redirects to `/` ; `GET /api/users` → 403 |
| 4 | Bad password | wrong password | "Invalid email or password"; same for unknown e-mail |
| 5 | Lockout | 5 wrong passwords for `user.au.ar@…` then the right one | 423 "temporarily locked"; Admin → Users → **Unlock**; login works |
| 6 | Reset password | Forgot password → open http://localhost:8025 → click link → set new password | success; old password rejected; link can't be reused |
| 7 | Weak password | try `password` on reset/profile | checklist shows missing rules; server returns 422 |
| 8 | Suspend user | Admin sets a signed-in user to *suspended* | that user's next request returns to login; login says account is suspended |
| 9 | Create user | Admin → New user | appears in table; duplicate e-mail → 409 message |
| 10 | CSRF | `curl -b cookies -X POST /api/auth/logout` without header | 403 |
| 11 | Session expiry/logout | Sign out, press Back | redirected to login; old cookie replay → 401 |
| 12 | Audit | Admin → Audit log, filter *Failure* | failed logins, lockouts, blocked attempts visible |
| 13 | Rate limit | 11 rapid login attempts | 429 "Too many requests" |
| 14 | Queue resilience | `docker compose stop worker`, request reset, `docker compose start worker` | e-mail delivered after worker returns (message waited in RabbitMQ) |
