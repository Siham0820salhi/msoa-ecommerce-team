import secrets
from dataclasses import dataclass
from typing import Optional

import jwt
from fastapi import Header

from app import config
from app.clients import auth_client
from app.errors import ApiError


@dataclass(frozen=True)
class Caller:
    """Who is calling Orders: an end user (JWT) or another trusted service (service key)."""

    user_id: Optional[str] = None
    role: Optional[str] = None
    is_service: bool = False
    authorization: Optional[str] = None

    @property
    def is_admin(self) -> bool:
        return self.role == "ADMIN"


def validate_jwt(authorization: str) -> dict:
    """LAB 9: validate the JWT locally, without calling the Auth service.

    Checks: HS256 signature with the shared secret, expiry (exp), required claims
    (sub, role, exp) and a user role (CUSTOMER or ADMIN). OAuth client tokens,
    which have no user role, are rejected.
    """
    if not config.JWT_SECRET:
        raise ApiError(503, "JWT configuration is missing")
    token = authorization.split(" ", 1)[1].strip()
    if not token:
        raise ApiError(401, "Authentication required")
    try:
        payload = jwt.decode(
            token,
            config.JWT_SECRET,
            algorithms=[config.JWT_ALGORITHM],
            options={"require": ["sub", "role", "exp"]},
        )
    except jwt.ExpiredSignatureError:
        raise ApiError(401, "Token expired")
    except jwt.InvalidTokenError:
        raise ApiError(401, "Invalid token")
    role = str(payload.get("role") or "").upper()
    if not payload.get("sub") or role not in config.USER_ROLES:
        raise ApiError(401, "Invalid token claims")
    return {"id": str(payload["sub"]), "role": role}


def get_caller(
    authorization: Optional[str] = Header(default=None),
    x_service_key: Optional[str] = Header(default=None),
) -> Caller:
    # Service-to-service call (Payments, Shipping): shared secret.
    if x_service_key is not None:
        if secrets.compare_digest(x_service_key.encode(), config.INTERNAL_API_KEY.encode()):
            return Caller(is_service=True)
        raise ApiError(401, "Invalid service key")

    # DEV ONLY: Auth service not available.
    if config.AUTH_MODE == "disabled":
        return Caller(is_service=True)

    # End user: Bearer token.
    if not authorization or not authorization.lower().startswith("bearer "):
        raise ApiError(401, "Authentication required")
    if config.AUTH_MODE == "remote":
        user = auth_client.verify_token(authorization)
    else:
        user = validate_jwt(authorization)
    role = str(user.get("role") or "").upper() or None
    return Caller(user_id=user["id"], role=role, authorization=authorization)
