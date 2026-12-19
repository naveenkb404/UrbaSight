# UrbaSight Backend — Provider-Neutral Production Dockerfile
FROM python:3.12-slim AS builder

WORKDIR /build
RUN pip install --no-cache-dir --upgrade pip
COPY requirements.txt .
# Install runtime dependencies excluding pytest/dev-only test runner packages
RUN grep -viE "^(pytest)" requirements.txt > requirements.prod.txt \
    && pip wheel --no-cache-dir --wheel-dir /wheels -r requirements.prod.txt

FROM python:3.12-slim AS runtime

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    EVIDENCE_STORAGE_DIR=/var/lib/urbasight/evidence

WORKDIR /app

RUN groupadd --system urbasight \
    && useradd --system --gid urbasight --create-home urbasight \
    && mkdir -p /var/lib/urbasight/evidence \
    && chown -R urbasight:urbasight /var/lib/urbasight

COPY --from=builder /wheels /wheels
RUN pip install --no-cache-dir /wheels/* && rm -rf /wheels

COPY alembic.ini ./
COPY alembic ./alembic
COPY app ./app

RUN chown -R urbasight:urbasight /app
USER urbasight

EXPOSE 8000

HEALTHCHECK --interval=30s --timeout=5s --start-period=15s --retries=3 \
    CMD python -c "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8000/health', timeout=3)" || exit 1

CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000", "--workers", "2"]
