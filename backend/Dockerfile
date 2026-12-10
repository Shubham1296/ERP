FROM python:3.12-slim AS base
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 PIP_NO_CACHE_DIR=1
WORKDIR /app
RUN useradd --create-home --uid 1000 app
COPY requirements.txt requirements-dev.txt ./
RUN pip install -r requirements.txt
COPY . .
RUN chmod +x entrypoint.sh && chown -R app:app /app
USER app
EXPOSE 8000
ENTRYPOINT ["./entrypoint.sh"]

# `docker compose --profile test run --rm backend-tests`
FROM base AS test
USER root
RUN pip install -r requirements-dev.txt
USER app
CMD ["pytest", "-q"]

FROM base AS runtime
