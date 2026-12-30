import os

# LAB 4: keep tests broker-free.
os.environ.setdefault("OUTBOX_PUBLISHER_ENABLED", "false")

# LAB 9: isolated credentials used only by automated tests.
os.environ.setdefault("JWT_SECRET", "payments-test-jwt-secret")
os.environ.setdefault("ACCOUNTING_OAUTH_CLIENT_ID", "accounting-test-client")
os.environ.setdefault("INTERNAL_API_KEY", "payments-test-internal-key")

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.main import app
from app.database import Base, get_db
from app.security import require_accounting_read, require_internal_service

TEST_DATABASE_URL = "sqlite:///:memory:"

test_engine = create_engine(
    TEST_DATABASE_URL,
    connect_args={"check_same_thread": False},
    poolclass=StaticPool,
)
TestingSessionLocal = sessionmaker(
    autocommit=False,
    autoflush=False,
    bind=test_engine,
)


def override_get_db():
    db = TestingSessionLocal()
    try:
        yield db
    finally:
        db.close()


@pytest.fixture(autouse=True)
def setup_db():
    """Create all tables before each test, drop after."""
    Base.metadata.create_all(bind=test_engine)
    yield
    Base.metadata.drop_all(bind=test_engine)


@pytest.fixture
def client():
    """Business regression tests: authentication dependencies are isolated."""
    app.dependency_overrides.clear()
    app.dependency_overrides[get_db] = override_get_db
    app.dependency_overrides[require_accounting_read] = (
        lambda: "accounting-test-client"
    )
    app.dependency_overrides[require_internal_service] = lambda: True

    with TestClient(app) as c:
        yield c

    app.dependency_overrides.clear()


@pytest.fixture
def secure_client():
    """Security tests: use the real JWT and internal-key dependencies."""
    app.dependency_overrides.clear()
    app.dependency_overrides[get_db] = override_get_db

    with TestClient(app) as c:
        yield c

    app.dependency_overrides.clear()
