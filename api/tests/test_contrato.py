from pathlib import Path
import yaml
from fastapi.testclient import TestClient


def test_contrato_openapi_rutas_criticas(client: TestClient) -> None:
    ruta_contrato = Path(__file__).resolve().parents[2] / "contrato" / "openapi.yaml"
    assert ruta_contrato.exists(), "No existe contrato/openapi.yaml"

    especificacion = yaml.safe_load(ruta_contrato.read_text(encoding="utf-8"))
    rutas_contrato = set(especificacion.get("paths", {}).keys())

    esquema_app = client.app.openapi()
    rutas_app = set(esquema_app.get("paths", {}).keys())

    faltantes = rutas_contrato - rutas_app
    assert not faltantes, f"Rutas del contrato no implementadas en FastAPI: {faltantes}"
