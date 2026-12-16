import pytest
from fastapi.testclient import TestClient
from app.main import app


@pytest.fixture
def client() -> TestClient:
    return TestClient(app)


@pytest.fixture
def headers_auth() -> dict[str, str]:
    # Corresponde al hash configurado en .env.example (123456)
    return {"X-Api-Key": "123456"}