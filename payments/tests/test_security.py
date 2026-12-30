import os
import time

import jwt


JWT_SECRET = os.environ["JWT_SECRET"]
ACCOUNTING_CLIENT_ID = os.environ["ACCOUNTING_OAUTH_CLIENT_ID"]
INTERNAL_API_KEY = os.environ["INTERNAL_API_KEY"]


def make_token(client_id=ACCOUNTING_CLIENT_ID, scope="payments:read"):
    now = int(time.time())
    payload = {
        "sub": client_id,
        "client_id": client_id,
        "scope": scope,
        "iat": now,
        "exp": now + 300,
    }
    return jwt.encode(payload, JWT_SECRET, algorithm="HS256")


def test_list_payments_without_token_returns_401(secure_client):
    response = secure_client.get("/api/payments")
    assert response.status_code == 401


def test_list_payments_with_invalid_token_returns_401(secure_client):
    response = secure_client.get(
        "/api/payments",
        headers={"Authorization": "Bearer invalid-token"},
    )
    assert response.status_code == 401


def test_list_payments_with_wrong_client_returns_403(secure_client):
    token = make_token(client_id="another-client")

    response = secure_client.get(
        "/api/payments",
        headers={"Authorization": f"Bearer {token}"},
    )
    assert response.status_code == 403


def test_list_payments_without_required_scope_returns_403(secure_client):
    token = make_token(scope="catalog:read")

    response = secure_client.get(
        "/api/payments",
        headers={"Authorization": f"Bearer {token}"},
    )
    assert response.status_code == 403


def test_accounting_token_can_list_payments(secure_client):
    token = make_token()

    response = secure_client.get(
        "/api/payments",
        headers={"Authorization": f"Bearer {token}"},
    )
    assert response.status_code == 200
    assert response.json() == []


def test_create_payment_without_internal_key_returns_401(secure_client):
    response = secure_client.post(
        "/api/payments",
        json={"orderId": "security-order-1", "method": "CARD"},
    )
    assert response.status_code == 401


def test_accounting_token_cannot_create_payment(secure_client):
    token = make_token()

    response = secure_client.post(
        "/api/payments",
        json={"orderId": "security-order-2", "method": "CARD"},
        headers={"Authorization": f"Bearer {token}"},
    )
    assert response.status_code == 401


def test_internal_key_can_create_payment(secure_client):
    response = secure_client.post(
        "/api/payments",
        json={"orderId": "security-order-3", "method": "CARD"},
        headers={"X-Service-Key": INTERNAL_API_KEY},
    )
    assert response.status_code == 201
    assert response.json()["orderId"] == "security-order-3"


def test_outbox_without_internal_key_returns_401(secure_client):
    response = secure_client.get("/api/payments/outbox")
    assert response.status_code == 401


def test_internal_key_can_read_outbox(secure_client):
    response = secure_client.get(
        "/api/payments/outbox",
        headers={"X-Service-Key": INTERNAL_API_KEY},
    )
    assert response.status_code == 200
    assert isinstance(response.json(), list)
