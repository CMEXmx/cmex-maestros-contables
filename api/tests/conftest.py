import pytest
from fastapi.testclient import TestClient

from app.core import seguridad
from app.core.config import settings
from tests.firmas import CONSUMIDORES_PRUEBAS, token


@pytest.fixture(autouse=True)
def _consumidores_de_prueba(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(settings, "consumidores", CONSUMIDORES_PRUEBAS)
    seguridad.consumidores.cache_clear()


@pytest.fixture
def client() -> TestClient:
    return TestClient(app_principal())


def app_principal():  # noqa: ANN201
    from app.main import app

    return app


@pytest.fixture
def headers_auth() -> dict[str, str]:
    return {"Authorization": f"Bearer {token()}"}
