from fastapi.testclient import TestClient


def test_bloqueo_cambio_en_mes_cerrado(client: TestClient, headers_auth: dict[str, str]) -> None:
    resp_cierre = client.post(
        "/v1/meses-cerrados",
        json={"anio": 2025, "mes": 1},
        headers=headers_auth,
    )
    assert resp_cierre.status_code in (201, 409)

    resp_regla = client.post(
        "/v1/reglas-imputacion",
        json={
            "sistema": "BT",
            "concepto": "HOTEL",
            "cuenta": "63102001",
            "vigente_desde": "2025-01-15",
        },
        headers=headers_auth,
    )
    assert resp_regla.status_code == 409
    assert resp_regla.headers["content-type"].startswith("application/problem+json")
    cuerpo = resp_regla.json()
    assert cuerpo["status"] == 409
    assert "cerrado" in cuerpo["detail"].lower()
