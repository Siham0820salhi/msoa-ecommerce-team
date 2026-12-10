# ---------------------------------------------------------------------------
# Shipping microservice (LAB 6)
#
# One image, two roles. The REST API and the RabbitMQ consumer share the same
# code and the same database, so they ship as one image and compose starts two
# containers from it:
#
#   shipping           -> default CMD, the REST API on 8086
#   shipping-consumer  -> command: ["python", "consumer_main.py"]
#
# The consumer container serves no HTTP, so it must switch the healthcheck off:
#
#   shipping-consumer:
#     image: hasnaeelmir/msoa-shipping:1.0
#     command: ["python", "consumer_main.py"]
#     healthcheck:
#       disable: true
#
# Single stage: pure Python, no compilation step, so a multi-stage build would
# remove nothing from the final image (see docs/lab6/shipping.md, Q8).
# ---------------------------------------------------------------------------
FROM python:3.12-slim

# PYTHONDONTWRITEBYTECODE: no .pyc files, the image stays smaller.
# PYTHONUNBUFFERED: the consumer's log lines reach `docker logs` immediately
# instead of sitting in a buffer, which matters when diagnosing retries.
ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1

WORKDIR /app

# --- Dependencies first ----------------------------------------------------
# Copied before the source so the pip layer is reused while requirements.txt
# is unchanged; copying the code first would reinstall everything on each
# edit (Q6b).
COPY requirements.txt ./
RUN pip install --no-cache-dir -r requirements.txt

# --- Application code ------------------------------------------------------
# .dockerignore keeps out .env, *.db, tests/ and __pycache__/.
COPY . .

# --- Runtime configuration -------------------------------------------------
# Defaults for the Docker network, all overridable from compose. The queue
# topology must stay identical to the Payments publisher's, otherwise RabbitMQ
# rejects the second declaration with PRECONDITION_FAILED.
# INTERNAL_API_KEY is deliberately not baked in: it is supplied at run time.
ENV PORT=8086 \
    DATABASE_URL=sqlite:////data/shipping.db \
    RABBITMQ_URL=amqp://guest:guest@rabbitmq:5672/%2F \
    RABBITMQ_QUEUE=shipment.requests \
    RABBITMQ_DLX=shipment.dlx \
    RABBITMQ_DLQ=shipment.requests.dlq \
    ORDERS_URL=http://orders:8084 \
    CONSUMER_MAX_ATTEMPTS=5 \
    CONSUMER_RETRY_DELAY=2 \
    CONSUMER_PREFETCH=1

# Dedicated directory for the SQLite file. Both containers mount the SAME
# volume here: the consumer writes the shipment, the REST API serves it (Q12).
RUN mkdir -p /data
VOLUME ["/data"]

# Declares the port; it does NOT publish it on the host (Q7c).
EXPOSE 8086

# Applies to the REST container. The consumer container disables it, see above.
HEALTHCHECK --interval=10s --timeout=3s --start-period=10s --retries=5 \
    CMD python -c "import urllib.request,sys; sys.exit(0 if urllib.request.urlopen('http://127.0.0.1:8086/health', timeout=2).status==200 else 1)"

# Exec form: the process becomes PID 1 and receives SIGTERM directly, so the
# consumer's signal handler can stop consuming and close the channel cleanly
# rather than being killed mid-message.
CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8086"]
