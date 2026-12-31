"""LAB 9: local JWT validation in Orders and mTLS client behaviour."""
import time

import jwt
import pytest

from app import config
from app.clients import inventory_client
from app.errors import ApiError

SECRET = "test-jwt-secret-for-orders-lab9-32b"


def token(sub="user-1", role="CUSTOMER", exp_in=3600, secret=SECRET, **extra):
    now = int(time.time())
    payload = {"sub": sub, "role": role, "iat": now, "exp": now + exp_in, **extra}
    return {"Authorization": "Bearer " + jwt.encode(payload, secret, algorithm="HS256")}


@pytest.fixture
def local(monkeypatch, client):
    monkeypatch.setattr(config, "AUTH_MODE", "local")
    monkeypatch.setattr(config, "JWT_SECRET", SECRET)
    return client


def create(client, headers):
    return client.post("/api/orders", json={"userId": "user-1", "customer": {"name": "Demo Customer", "address": "123 Main Street", "city": "Casablanca"}, "items": [{"productId": 1, "quantity": 1}]}, headers=headers)


def test_no_jwt_401(local):
    assert local.get("/api/orders?userId=user-1").status_code == 401


def test_invalid_signature_401(local):
    assert local.get("/api/orders?userId=user-1", headers=token(secret="wrong")).status_code == 401


def test_expired_jwt_401(local):
    assert local.get("/api/orders?userId=user-1", headers=token(exp_in=-10)).status_code == 401


def test_oauth_client_token_rejected_401(local):
    now = int(time.time())
    oauth = jwt.encode({"sub": "inventory-partner-01", "client_id": "inventory-partner-01",
                        "scope": "inventory:read", "exp": now + 600}, SECRET, algorithm="HS256")
    assert local.get("/api/orders?userId=user-1", headers={"Authorization": "Bearer " + oauth}).status_code == 401


def test_other_customer_forbidden_403(local):
    assert local.get("/api/orders?userId=user-1", headers=token(sub="user-2")).status_code == 403


def test_owner_and_admin_allowed(local):
    created = create(local, token())
    assert created.status_code == 201
    oid = created.json()["id"]
    assert local.get(f"/api/orders/{oid}", headers=token()).status_code == 200
    assert local.get(f"/api/orders/{oid}", headers=token(sub="user-2")).status_code == 403
    assert local.get(f"/api/orders/{oid}", headers=token(sub="admin-1", role="ADMIN")).status_code == 200


def test_validation_does_not_call_auth(local, monkeypatch):
    def boom(_):
        raise AssertionError("Auth must not be called in local mode")
    from app.clients import auth_client
    monkeypatch.setattr(auth_client, "verify_token", boom)
    assert local.get("/api/orders?userId=user-1", headers=token()).status_code == 200


def test_missing_secret_503(local, monkeypatch):
    monkeypatch.setattr(config, "JWT_SECRET", "")
    assert local.get("/api/orders?userId=user-1", headers=token()).status_code == 503


def test_mtls_missing_certificates_returns_503(monkeypatch, tmp_path):
    monkeypatch.setattr(config, "MTLS_ENABLED", True)
    monkeypatch.setattr(config, "MTLS_CERT_DIR", str(tmp_path))
    with pytest.raises(ApiError) as exc:
        inventory_client._invoke("ReserveStock", [{"productId": 1, "quantity": 1}], "Bearer x")
    assert exc.value.status_code == 503
