#!/bin/sh
# With arguments (e.g. the worker or pytest) run them as-is; otherwise
# migrate, seed and start the API.
set -e
if [ "$#" -gt 0 ]; then
  exec "$@"
fi
alembic upgrade head
python -m app.seed
# --forwarded-allow-ips: the API only listens inside the compose network behind nginx.
exec uvicorn app.main:app --host 0.0.0.0 --port 8000 --proxy-headers --forwarded-allow-ips="*"
