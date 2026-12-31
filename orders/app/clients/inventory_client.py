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

def _mtls_credentials():
    """LAB 9: Orders presents its client certificate and trusts only the team CA."""
    cert_dir = Path(config.MTLS_CERT_DIR)
    try:
        return grpc.ssl_channel_credentials(
            root_certificates=(cert_dir / "ca.crt").read_bytes(),
            private_key=(cert_dir / "orders-client.key").read_bytes(),
            certificate_chain=(cert_dir / "orders-client.crt").read_bytes(),
        )
    except OSError as exc:
        raise ApiError(503, "Inventory unavailable: mTLS certificates are missing") from exc


def _channel():
    if config.MTLS_ENABLED:
        options = []
        if config.MTLS_SERVER_NAME:
            options.append(("grpc.ssl_target_name_override", config.MTLS_SERVER_NAME))
        return grpc.secure_channel(config.INVENTORY_GRPC_TARGET, _mtls_credentials(), options=options)
    return grpc.insecure_channel(config.INVENTORY_GRPC_TARGET)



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

    # The user's JWT is forwarded only when there is one (a service caller has none).
    metadata = [("x-service-key", config.INTERNAL_API_KEY)]
    if authorization:
        metadata.append(("authorization", authorization))

    try:
        with _channel() as channel:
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