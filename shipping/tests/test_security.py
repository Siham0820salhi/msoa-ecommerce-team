from fastapi.testclient import TestClient

SAMPLE_PAYLOAD = {
    "orderId": "security-order-001",
    "address": {
        "name": "Security Test",
        "address": "123 Main Street",
        "city": "Casablanca",
    },
}

TEST_INTERNAL_API_KEY = "test-shipping-internal-key"


def test_create_without_key_rejected(secure_client: TestClient):
    response = secure_client.post("/api/shipments", json=SAMPLE_PAYLOAD)
    assert response.status_code == 401


def test_create_with_wrong_key_rejected(secure_client: TestClient):
    response = secure_client.post(
        "/api/shipments",
        json=SAMPLE_PAYLOAD,
        headers={"X-Service-Key": "wrong-key"},
    )
    assert response.status_code == 401


def test_create_with_valid_key_allowed(secure_client: TestClient):
    response = secure_client.post(
        "/api/shipments",
        json=SAMPLE_PAYLOAD,
        headers={"X-Service-Key": TEST_INTERNAL_API_KEY},
    )
    assert response.status_code == 201


def test_update_without_key_rejected(secure_client: TestClient):
    response = secure_client.patch(
        "/api/shipments/nonexistent-id/status",
        json={"status": "SHIPPED"},
    )
    assert response.status_code == 401


def test_public_read_remains_available(secure_client: TestClient):
    response = secure_client.get("/api/shipments")
    assert response.status_code == 200
