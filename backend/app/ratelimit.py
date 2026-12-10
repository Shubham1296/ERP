from slowapi import Limiter
from slowapi.util import get_remote_address

from app.config import settings

# Keyed by client IP (uvicorn --proxy-headers resolves X-Forwarded-For from nginx).
# In-memory storage is per process; use a Redis storage_uri if running several API replicas.
limiter = Limiter(
    key_func=get_remote_address,
    default_limits=[settings.default_rate_limit],
    enabled=settings.rate_limit_enabled,
)
