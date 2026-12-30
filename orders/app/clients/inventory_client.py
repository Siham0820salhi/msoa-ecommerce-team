"""gRPC client for the shared Inventory contract."""
import grpc
import os

from pathlib import Path
from app import config
from app.errors import ApiError
from app.clients import inventory_pb2 as pb

_CODES = {
    grpc.StatusCode.INVALID_ARGUMENT: 400,
    grpc.StatusCode.NOT_FOUND: 404,
    grpc.StatusCode.FAILED_PRECONDITION: 409,
    grpc.StatusCode.UNAVAILABLE: 503,
    grpc.StatusCode.DEADLINE_EXCEEDED: 503,
    grpc.StatusCode.UNAUTHENTICATED: 401,
    grpc.StatusCode.PERMISSION_DENIED: 403,
}


def _invoke(method, items, authorization=None):
    if not authorization:
        raise ApiError(401, "JWT required for Inventory operation")

    try:
        request = pb.ItemsRequest(
            items=[
                pb.Item(
                    product_id=i["productId"],
                    quantity=i["quantity"],
                )
                for i in items
            ]
        )
    except (ValueError, TypeError, OverflowError) as exc:
        raise ApiError(400, "Invalid inventory items") from exc

    metadata = (
        ("authorization", authorization),
        ("x-service-key", config.INTERNAL_API_KEY),
    )

    try:
        cert_dir = Path(os.getenv("MTLS_CERT_DIR", "/run/mtls"))

        credentials = grpc.ssl_channel_credentials(
            root_certificates=(cert_dir / "ca.crt").read_bytes(),
            private_key=(cert_dir / "orders-client.key").read_bytes(),
            certificate_chain=(cert_dir / "orders-client.crt").read_bytes(),
        )

        with grpc.secure_channel(
            config.INVENTORY_GRPC_TARGET,
            credentials,
        ) as channel:
            rpc = channel.unary_unary(
                "/inventory.InventoryService/" + method,
                request_serializer=pb.ItemsRequest.SerializeToString,
                response_deserializer=pb.ReserveResponse.FromString,
            )
            response = rpc(
                request,
                timeout=config.GRPC_TIMEOUT,
                metadata=metadata,
            )

    except grpc.RpcError as exc:
        code = _CODES.get(exc.code(), 502)
        message = exc.details() or "Inventory request failed"

        if code == 503:
            message = "Inventory service unavailable: " + message

        raise ApiError(code, message) from exc

    if not response.success:
        raise ApiError(
            409 if method == "ReserveStock" else 502,
            response.message or "Inventory operation refused",
        )


def reserve(items, authorization=None):
    _invoke("ReserveStock", items, authorization)


def release(items, authorization=None):
    _invoke("ReleaseStock", items, authorization)