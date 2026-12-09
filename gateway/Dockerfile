# API Gateway (port 8080) - LAB 6
FROM python:3.13-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1

WORKDIR /app

COPY requirements.txt .
RUN pip install -r requirements.txt

COPY main.py registry.py registry.docker.json ./

RUN useradd --create-home --uid 10001 appuser
USER appuser

# The in-memory registry is empty after every start. In Docker it is filled at
# start-up from this file (the 6 services with their Compose names).
# Mount another file on this path, or change REGISTRY_FILE, to use other addresses.
ENV REGISTRY_FILE=/app/registry.docker.json

EXPOSE 8080

HEALTHCHECK --interval=30s --timeout=3s --start-period=10s --retries=3 \
    CMD python -c "import sys, urllib.request; sys.exit(0 if urllib.request.urlopen('http://127.0.0.1:8080/health', timeout=2).status == 200 else 1)"

CMD ["uvicorn", "main:app", "--host", "0.0.0.0", "--port", "8080"]
