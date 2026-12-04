import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.ai import MockAIClient, get_ai_client
from app.database import Base, get_db
from app.main import app
from app.rate_limit import LoginRateLimiter, get_login_limiter


@pytest.fixture
def client():
    """A test client backed by a fresh in-memory database and the mock AI."""
    engine = create_engine(
        "sqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,  # one shared connection, so every session sees the same in-memory DB
    )
    TestSession = sessionmaker(bind=engine, autoflush=False, expire_on_commit=False)
    Base.metadata.create_all(bind=engine)

    def override_get_db():
        db = TestSession()
        try:
            yield db
        finally:
            db.close()

    app.dependency_overrides[get_db] = override_get_db
    app.dependency_overrides[get_ai_client] = lambda: MockAIClient()
    limiter = LoginRateLimiter(max_failures=5, window_seconds=300)  # fresh per test
    app.dependency_overrides[get_login_limiter] = lambda: limiter
    yield TestClient(app)
    app.dependency_overrides.clear()


def register(client: TestClient, email: str = "arun@example.com", password: str = "secret123") -> str:
    response = client.post(
        "/api/auth/register", json={"email": email, "password": password, "name": "Arun"}
    )
    assert response.status_code == 201, response.text
    return response.json()["access_token"]


def auth_header(token: str) -> dict[str, str]:
    return {"Authorization": f"Bearer {token}"}
