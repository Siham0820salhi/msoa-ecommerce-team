
FROM python:3.11-slim

WORKDIR /app

ENV PYTHONUNBUFFERED=1
ENV PYTHONPATH=/app

COPY requirements.txt /app/requirements.txt

RUN pip install --no-cache-dir -r /app/requirements.txt

RUN mkdir -p /app/inventory

COPY main.py database.py events.py grpc_server.py security.py inventory_pb2.py inventory_pb2_grpc.py __init__.py /app/inventory/

EXPOSE 8083 50051

CMD ["uvicorn", "inventory.main:app", "--host", "0.0.0.0", "--port", "8083"]
