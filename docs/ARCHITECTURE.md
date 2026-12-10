# Architecture & technology decisions

```
Browser ──► nginx :80 (React build, security headers) ──/api──► FastAPI ──► PostgreSQL
                                                                  │
                                                                  └─► RabbitMQ ─► worker ─► SMTP (Mailpit)
```

| Decision | Why |
|---|---|
| **FastAPI + Pydantic** | typed validation at the edge, automatic OpenAPI docs, simple dependency-injection for auth/permissions |
| **SQLAlchemy 2 + Alembic** | explicit, reviewable migrations; ORM bound parameters ⇒ no SQL injection |
| **Sync endpoints** | work is DB-bound and Argon2 is CPU-bound; FastAPI runs sync routes in a threadpool, so async adds complexity without gain |
| **JWT in httpOnly cookie + `sessions` table** | JS can't read it (XSS-safe); the server can still revoke it (logout, deactivation, password reset) – the usual JWT weakness |
| **Same-origin via nginx proxy** | no CORS surface, `SameSite=Lax` cookies work, one public port |
| **Roles/locations/teams as rows** | adding one is an INSERT; role `parent_id` gives hierarchy; UI nav is permission-driven |
| **Permission codes, not role checks** | endpoints say `require_permission("users:manage")`; new roles reuse them |
| **RabbitMQ for e-mail only** | slow/unreliable I/O is isolated from the request path. Audit stays transactional (see README). Publishing failure is logged, never breaks the API response |
| **Mailpit** | real SMTP flow with zero risk of sending real e-mail |
| **React + Vite + TS, no UI kit** | small bundle, strict typing, accessible hand-written components (labels, `aria-invalid`, `role=alert`), light/dark via CSS variables |

Scaling notes: API is stateless (state in Postgres) so it scales horizontally; the in-memory rate limiter should then move to Redis (`Limiter(storage_uri=...)`); workers scale by adding consumers.
