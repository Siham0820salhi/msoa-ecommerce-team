FROM python:3.11-slim
WORKDIR /app
ENV PYTHONUNBUFFERED=1 \
    DB_PATH=/data/inventory.db

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY main.py grpc_server.py inventory_pb2.py inventory_pb2_grpc.py ./
COPY inventory.db /data/inventory.db

# REST : 8083 ; gRPC : 50051 (autre commande, voir compose)
EXPOSE 8083 50051

CMD ["uvicorn", "main:app", "--host", "0.0.0.0", "--port", "8083"]