# ---------------------------------------------------------------------------
# Payments microservice (LAB 6)
#
# Single stage: the service is pure Python with no compilation step, so a
# multi-stage build would add complexity without removing anything from the
# final image (see docs/lab6/payments.md, Q8).
# ---------------------------------------------------------------------------
FROM python:3.12-slim

# PYTHONDONTWRITEBYTECODE: no .pyc files, the image stays smaller.
# PYTHONUNBUFFERED: logs reach `docker logs` immediately instead of being
# held in a buffer, which matters for the outbox publisher's messages.
ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1

WORKDIR /app

# --- Dependencies first ----------------------------------------------------
# requirements.txt is copied on its own, before the source code, so that this
# layer is reused as long as the dependency list is unchanged. Copying the
# whole source first would invalidate the pip layer on every code edit and
# force a full reinstall (Q6b).
COPY requirements.txt ./
RUN pip install --no-cache-dir -r requirements.txt

# --- Application code ------------------------------------------------------
# .dockerignore keeps out .env, *.db, tests/ and __pycache__/.
COPY . .

# --- Runtime configuration -------------------------------------------------
# Defaults for the Docker network. Every one is overridable from compose, and
# none of them is a secret: INTERNAL_API_KEY is deliberately NOT baked in, it
# is supplied at run time by the deployment.
ENV PORT=8085 \
    DATABASE_URL=sqlite:////data/payments.db \
    RABBITMQ_URL=amqp://guest:guest@rabbitmq:5672/%2F \
    RABBITMQ_QUEUE=shipment.requests \
    RABBITMQ_DLX=shipment.dlx \
    ORDERS_URL=http://orders:8084 \
    OUTBOX_PUBLISHER_ENABLED=true

# Dedicated directory for the SQLite file, mounted as a volume in compose so
# that payments survive `docker compose down` (Q12).
RUN mkdir -p /data
VOLUME ["/data"]

# Declares the port for readers and for compose; it does NOT publish it on the
# host. Reaching the service from outside still requires -p / ports: (Q7c).
EXPOSE 8085

# Reports the service as healthy only once FastAPI answers, so compose can
# gate dependent services on it. Uses the standard library: no curl in slim.
HEALTHCHECK --interval=10s --timeout=3s --start-period=10s --retries=5 \
    CMD python -c "import urllib.request,sys; sys.exit(0 if urllib.request.urlopen('http://127.0.0.1:8085/health', timeout=2).status==200 else 1)"

# Exec form: uvicorn becomes PID 1 and receives SIGTERM directly, so the
# outbox worker is stopped cleanly on `docker compose down`.
# --host 0.0.0.0 is required: binding to localhost would make the service
# unreachable from outside its own container.
CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8085"]
