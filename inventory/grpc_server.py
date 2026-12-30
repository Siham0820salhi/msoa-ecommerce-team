"""Serveur gRPC d'Inventory (port 50051).
Réutilise les fonctions REST de main.py : même logique atomique."""
from concurrent import futures

import os
import grpc
from pydantic import ValidationError

from pathlib import Path
from inventory import inventory_pb2, inventory_pb2_grpc
from inventory.main import ApiError, Item, ItemsRequest, check, release, reserve
from inventory.security import validate_grpc_token

PORT = 50051

GRPC_CODES = {
    400: grpc.StatusCode.INVALID_ARGUMENT,
    404: grpc.StatusCode.NOT_FOUND,
    409: grpc.StatusCode.FAILED_PRECONDITION,
}


def to_request(request) -> ItemsRequest:
    return ItemsRequest(
        items=[
            Item(productId=i.product_id, quantity=i.quantity)
            for i in request.items
        ],
        reservation_id=request.reservation_id or None,
    )

class InventoryServicer(inventory_pb2_grpc.InventoryServiceServicer):
    def CheckStock(self, request, context):
        try:
            result = check(to_request(request))
        except ValidationError:
            context.abort(grpc.StatusCode.INVALID_ARGUMENT, "productId and quantity > 0 required")
        return inventory_pb2.CheckResponse(available=result["available"])

    def ReserveStock(self, request, context):
        validate_grpc_token(context, {"CUSTOMER", "ADMIN", "SERVICE"})
        try:
            reserve(to_request(request))
        except ValidationError:
            context.abort(grpc.StatusCode.INVALID_ARGUMENT, "productId and quantity > 0 required")
        except ApiError as e:
            context.abort(GRPC_CODES.get(e.status, grpc.StatusCode.INTERNAL), e.message)
        return inventory_pb2.ReserveResponse(success=True, message="reserved")

    def ReleaseStock(self, request, context):
        validate_grpc_token(context, {"CUSTOMER", "ADMIN", "SERVICE"})
        try:
            release(to_request(request))
        except ValidationError:
            context.abort(grpc.StatusCode.INVALID_ARGUMENT, "productId and quantity > 0 required")
        except ApiError as e:
            context.abort(GRPC_CODES.get(e.status, grpc.StatusCode.INTERNAL), e.message)
        return inventory_pb2.ReserveResponse(success=True, message="released")


def serve():
    cert_dir = Path(os.getenv("MTLS_CERT_DIR", "/run/mtls"))

    # Certificat et clé privée du serveur Inventory
    private_key = (cert_dir / "inventory-server.key").read_bytes()
    certificate_chain = (cert_dir / "inventory-server.crt").read_bytes()

    # CA utilisée pour vérifier le certificat client Orders
    root_certificates = (cert_dir / "ca.crt").read_bytes()

    credentials = grpc.ssl_server_credentials(
        [(private_key, certificate_chain)],
        root_certificates=root_certificates,
        require_client_auth=True,
    )

    server = grpc.server(futures.ThreadPoolExecutor(max_workers=10))

    inventory_pb2_grpc.add_InventoryServiceServicer_to_server(
        InventoryServicer(), server
    )

    port = server.add_secure_port(f"[::]:{PORT}", credentials)

    if port == 0:
        raise RuntimeError("Unable to start secure gRPC server")

    server.start()
    print(f"Inventory secure gRPC server listening on port {PORT} (mTLS)")
    server.wait_for_termination()


if __name__ == "__main__":
    serve()