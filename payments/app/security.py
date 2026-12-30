import secrets
from typing import Optional

import jwt
from fastapi import Header, HTTPException, status

from app import config


def require_accounting_read(
    authorization: Optional[str] = Header(default=None),
):
    """Allow only Accounting OAuth tokens with payments:read scope."""

    if not config.JWT_SECRET or not config.ACCOUNTING_OAUTH_CLIENT_ID:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Accounting authentication is not configured",
        )

    if not authorization or not authorization.lower().startswith("bearer "):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Bearer token required",
        )

    token = authorization.split(" ", 1)[1].strip()
    if not token:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Bearer token required",
        )

    try:
        claims = jwt.decode(
            token,
            config.JWT_SECRET,
            algorithms=[config.JWT_ALGORITHM],
            options={"require": ["exp", "sub", "client_id", "scope"]},
        )
    except jwt.ExpiredSignatureError:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Token expired",
        )
    except jwt.InvalidTokenError:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid token",
        )

    client_id = claims.get("client_id")
    if (
        client_id != config.ACCOUNTING_OAUTH_CLIENT_ID
        or claims.get("sub") != client_id
    ):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Accounting client required",
        )

    scopes = set(str(claims.get("scope", "")).split())
    if "payments:read" not in scopes:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Insufficient scope",
        )

    return client_id


def require_internal_service(
    x_service_key: Optional[str] = Header(default=None),
):
    """Allow trusted internal services authenticated by shared API key."""

    if not config.INTERNAL_API_KEY:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Internal service authentication is not configured",
        )

    if not x_service_key or not secrets.compare_digest(
        x_service_key.encode(),
        config.INTERNAL_API_KEY.encode(),
    ):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Valid X-Service-Key required",
        )

    return True
