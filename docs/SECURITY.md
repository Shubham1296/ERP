# Security measures

| Threat | Mitigation |
|---|---|
| Password storage | **Argon2id**, per-hash random salt, transparent re-hash when parameters change |
| Weak passwords | ≥10 chars, upper/lower/digit/special, must not contain the e-mail name; enforced server-side (client mirrors it with a live checklist) |
| Brute force | per-IP rate limits (login 10/min, reset 5/min) **and** per-account lockout (5 failures → 15 min, 423 + `Retry-After`); admin unlock |
| Account enumeration | identical 401 body for unknown user / wrong password; dummy Argon2 verify equalises timing; forgot-password always 202; lock/inactive status revealed only after a correct password |
| Session theft / fixation | httpOnly + SameSite=Lax (+`Secure` via `COOKIE_SECURE`) cookie; short-lived JWT; server-side session row checked on **every** request; new `jti` per login |
| Session revocation | logout, deactivation/suspension, password change (other sessions) and reset (all sessions) revoke immediately |
| CSRF | synchroniser token: per-session random value embedded in the signed JWT, must be echoed in `X-CSRF-Token` on all writes (constant-time compare) + SameSite cookies |
| XSS | React escapes output; names restricted by validator (no `<>&"` etc.); CSP `default-src 'self'` from nginx; no `dangerouslySetInnerHTML`; token unreadable by JS |
| SQL injection | SQLAlchemy bound parameters only; `LIKE` wildcards in search are escaped; tested |
| Reset token abuse | 256-bit random, only SHA-256 stored, 30 min expiry, single use |
| Privilege escalation | permission checks server-side on every route; managers scoped to location+team in the query itself (out-of-scope ⇒ 404); admins can't demote/deactivate themselves |
| Clickjacking / sniffing / caching | `X-Frame-Options: DENY`, `nosniff`, `Referrer-Policy`, `Cache-Control: no-store` on API |
| Misconfiguration | production mode refuses the default `SECRET_KEY`; API docs off in production; container runs as non-root |
| Auditability | every auth event & admin change in `audit_logs` (IP, UA, outcome, JSON details), viewable by admins |

Known limits / production hardening: terminate TLS and set `COOKIE_SECURE=true`; move rate limiting to Redis for multi-replica; add MFA; rotate `SECRET_KEY` (invalidates sessions); ship audit logs to immutable storage; set nginx `X-Forwarded-For` from the real edge proxy.
