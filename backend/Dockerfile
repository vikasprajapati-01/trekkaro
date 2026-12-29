FROM python:3.11-slim AS base
WORKDIR /app
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt && pip check && useradd --system --uid 10001 trek
COPY app ./app
COPY alembic ./alembic
COPY alembic.ini .

FROM base AS checks
COPY requirements-test.txt .
RUN pip install --no-cache-dir -r requirements-test.txt && pip check
ENV COVERAGE_FILE=/tmp/.coverage
USER trek

FROM base AS runtime
ENV APP_ENV=production
USER trek
EXPOSE 8000
HEALTHCHECK --interval=30s --timeout=5s --start-period=20s --retries=3 \
  CMD python -c "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8000/health',timeout=3).close()"
CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000", "--proxy-headers", "--no-access-log", "--timeout-graceful-shutdown", "25"]
