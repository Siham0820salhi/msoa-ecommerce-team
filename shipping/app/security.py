import secrets

from fastapi import Header, HTTPException

from app import config


def require_internal_service(
    x_service_key: str | None = Header(default=None, alias="X-Service-Key"),
):
    expected_key = config.INTERNAL_API_KEY

    if not expected_key:
        raise HTTPException(
            status_code=503,
            detail="Internal service authentication is not configured",
        )

    if not x_service_key or not secrets.compare_digest(
        x_service_key, expected_key
    ):
        raise HTTPException(
            status_code=401,
            detail="Valid X-Service-Key required",
        )

    return True
