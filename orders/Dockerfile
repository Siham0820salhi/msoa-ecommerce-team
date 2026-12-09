# Orders service (port 8084) - LAB 6
FROM python:3.13-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1

WORKDIR /app

# Dependencies first: this layer is rebuilt only when requirements.txt changes.
COPY requirements.txt .
RUN pip install -r requirements.txt

# Application code only (see .dockerignore: no .env, no .db, no __pycache__, no tests).
COPY app ./app
COPY main.py .

# Run as a non-root user. /data holds the SQLite file and is meant to be a volume.
RUN useradd --create-home --uid 10001 appuser \
    && mkdir /data \
    && chown appuser:appuser /data
USER appuser

# Only what does not depend on the other containers is set here.
# The service URLs (AUTH_URL, CATALOG_URL, ...) are given at run time.
ENV DATABASE_URL=sqlite:////data/orders.db \
    PORT=8084

VOLUME ["/data"]
EXPOSE 8084

HEALTHCHECK --interval=30s --timeout=3s --start-period=10s --retries=3 \
    CMD python -c "import sys, urllib.request; sys.exit(0 if urllib.request.urlopen('http://127.0.0.1:8084/health', timeout=2).status == 200 else 1)"

CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8084"]
