import os
from functools import wraps

import hmac
import grpc
import jwt
from fastapi import Header, HTTPException


JWT_ALGORITHM = "HS256"


def validate_token(token: str, allowed_roles: set[str]) -> dict:
    secret = os.getenv("JWT_SECRET")

    if not secret:
        raise HTTPException(
            status_code=503,
            detail="JWT configuration is missing"
        )

    try:
        payload = jwt.decode(
            token,
            secret,
            algorithms=[JWT_ALGORITHM],
            options={"require": ["sub", "role", "exp"]}
        )
    except jwt.ExpiredSignatureError:
        raise HTTPException(status_code=401, detail="Token expired")
    except jwt.InvalidTokenError:
        raise HTTPException(status_code=401, detail="Invalid token")

    if not payload.get("sub") or not payload.get("role"):
        raise HTTPException(status_code=401, detail="Invalid token claims")

    if payload["role"].upper() not in allowed_roles:
        raise HTTPException(status_code=403, detail="Insufficient permissions")

    return payload


def require_roles(*roles: str):
    allowed_roles = {role.upper() for role in roles}

    def dependency(authorization: str | None = Header(default=None)):
        if not authorization or not authorization.lower().startswith("bearer "):
            raise HTTPException(status_code=401, detail="Authentication required")

        token = authorization.split(" ", 1)[1].strip()
        if not token:
            raise HTTPException(status_code=401, detail="Authentication required")

        return validate_token(token, allowed_roles)

    return dependency


def validate_grpc_token(context, allowed_roles: set[str]):
    metadata = dict(context.invocation_metadata())

    authorization = metadata.get("authorization")
    service_key = metadata.get("x-service-key")

    expected_key = os.getenv("INTERNAL_API_KEY")

    if not expected_key or not service_key:
        context.abort(
            grpc.StatusCode.UNAUTHENTICATED,
            "Service authentication required",
        )

    if not hmac.compare_digest(service_key, expected_key):
        context.abort(
            grpc.StatusCode.PERMISSION_DENIED,
            "Invalid service credentials",
        )

    if not authorization or not authorization.lower().startswith("bearer "):
        context.abort(
            grpc.StatusCode.UNAUTHENTICATED,
            "JWT required",
        )

    token = authorization.split(" ", 1)[1].strip()

    try:
        return validate_token(token, allowed_roles)
    except HTTPException as exc:
        code = (
            grpc.StatusCode.PERMISSION_DENIED
            if exc.status_code == 403
            else grpc.StatusCode.UNAUTHENTICATED
        )
        context.abort(code, exc.detail)
def require_scopes(*scopes: str):
    """Validate OAuth2 access token and required scopes."""

    required_scopes = set(scopes)

    def dependency(authorization: str | None = Header(default=None)):
        if not authorization or not authorization.lower().startswith("bearer "):
            raise HTTPException(
                status_code=401,
                detail="OAuth2 Bearer token required",
            )

        token = authorization.split(" ", 1)[1].strip()

        if not token:
            raise HTTPException(
                status_code=401,
                detail="OAuth2 Bearer token required",
            )

        secret = os.getenv("JWT_SECRET")

        if not secret:
            raise HTTPException(
                status_code=503,
                detail="OAuth2 configuration is missing",
            )

        try:
            payload = jwt.decode(
                token,
                secret,
                algorithms=[JWT_ALGORITHM],
                options={"require": ["sub", "client_id", "scope", "exp"]},
            )
        except jwt.ExpiredSignatureError:
            raise HTTPException(status_code=401, detail="OAuth2 token expired")
        except jwt.InvalidTokenError:
            raise HTTPException(status_code=401, detail="Invalid OAuth2 token")

        if payload.get("sub") != payload.get("client_id"):
            raise HTTPException(status_code=401, detail="Invalid OAuth2 client")

        granted_scopes = set(str(payload.get("scope", "")).split())

        if not required_scopes.issubset(granted_scopes):
            raise HTTPException(
                status_code=403,
                detail="Insufficient OAuth2 scope",
            )

        return payload

    return dependency
