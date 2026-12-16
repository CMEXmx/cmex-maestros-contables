from fastapi.testclient import TestClient
from sqlalchemy import text
from app.core.database import SessionLocal


def _obtener_centro_id_por_arcs(arcs: str) -> int:
    with SessionLocal() as db:
        row = db.execute(
            text(
                "SELECT centro_id FROM mc.centro_codigos "
                "WHERE sistema = N'ARCS' AND codigo = :arcs AND vigente_hasta IS NULL"
            ),
            {"arcs": arcs},
        ).first()
        assert row is not None, f"No se encontró centro semilla para ARCS {arcs}"
        return int(row.centro_id)


def test_casos_aceptacion_noviembre_2026(client: TestClient, headers_auth: dict[str, str]) -> None:
    cid_426006 = _obtener_centro_id_por_arcs("426006")
    cid_411002 = _obtener_centro_id_por_arcs("411002")
    cid_426014 = _obtener_centro_id_por_arcs("426014")
    cid_411301 = _obtener_centro_id_por_arcs("411301")
    cid_461101 = _obtener_centro_id_por_arcs("461101")
    cid_490001 = _obtener_centro_id_por_arcs("490001")

    payload = {
        "sistema": "BT",
        "fecha": "2026-11-23",
        "renglones": [
            {"ref": "5899-1", "concepto": "HOTEL",       "centro_id": cid_426006, "producto": "YI"},
            {"ref": "5899-2", "concepto": "VUELO",       "centro_id": cid_426006, "producto": "YI"},
            {"ref": "5899-3", "concepto": "FEE_AGENCIA", "centro_id": cid_426006, "producto": "YI"},
            {"ref": "5895-1", "concepto": "HOTEL",       "centro_id": cid_411002, "producto": "DH"},
            {"ref": "5900-1", "concepto": "FEE_AEREO",   "centro_id": cid_426014, "producto": "5A"},
            {"ref": "5836-1", "concepto": "VUELO",       "centro_id": cid_411301, "producto": "SK"},
            {"ref": "5815-1", "concepto": "HOTEL",       "centro_id": cid_461101, "producto": "SA"},
            {"ref": "5903-1", "concepto": "HOTEL",       "centro_id": cid_490001, "producto": None},
            {"ref": "ERR-1",  "concepto": "HOTEL",       "departamento_id": 999999, "producto": "YI"},
            {"ref": "ERR-2",  "concepto": "HOTEL",       "centro_id": cid_426006, "producto": "XX"},
        ],
    }

    resp = client.post("/v1/cadenas/resolver", json=payload, headers=headers_auth)
    assert resp.status_code == 200
    data = resp.json()
    assert data["version_maestros"].startswith("0x")

    por_ref = {r["ref"]: r for r in data["renglones"]}

    assert por_ref["5899-1"]["cadena"] == "ACU-041-426006-63102001-YI-998-000-0000-000"
    assert por_ref["5899-2"]["cadena"] == "ACU-041-426006-63101002-YI-998-000-0000-000"
    assert por_ref["5899-3"]["cadena"] == "ACU-041-426006-63109002-YI-998-000-0000-000"
    assert por_ref["5895-1"]["cadena"] == "ACU-041-411002-63102001-DH-998-000-0000-000"
    assert por_ref["5900-1"]["cadena"] == "ACU-041-426014-63109002-5A-998-000-0000-000"
    assert por_ref["5836-1"]["cadena"] == "ACU-041-411301-63101002-SK-161-000-0000-000"
    assert por_ref["5815-1"]["cadena"] == "ACU-041-461101-63102001-SA-998-000-0000-000"
    assert por_ref["5903-1"]["cadena"] == "ACU-041-490001-63102001-ZZ-999-000-0000-000"

    assert por_ref["ERR-1"]["cadena"] is None
    assert por_ref["ERR-1"]["faltantes"][0]["codigo"] == "SIN_CENTRO"

    assert por_ref["ERR-2"]["cadena"] is None
    assert por_ref["ERR-2"]["faltantes"][0]["codigo"] == "GL_INVALIDO"


def test_vigencia_futura_2027_no_altera_2026(
    client: TestClient, headers_auth: dict[str, str]
) -> None:
    cid_426006 = _obtener_centro_id_por_arcs("426006")

    # Obtener ETag actual del centro
    resp_get = client.get(f"/v1/centros/{cid_426006}", headers=headers_auth)
    assert resp_get.status_code == 200
    etag = resp_get.headers["ETag"]

    # Registrar cambio de canal a 999 a partir del 2027-01-01
    resp_vig = client.post(
        f"/v1/centros/{cid_426006}/vigencias",
        json={"vigente_desde": "2027-01-01", "canal": "999"},
        headers={**headers_auth, "If-Match": etag},
    )
    assert resp_vig.status_code in (201, 409)  # 409 si ya se ejecutó previamente en la misma BD

    # Consultar una fecha de 2026 y una de 2027
    resp_res = client.post(
        "/v1/cadenas/resolver",
        json={
            "sistema": "BT",
            "fecha": "2026-11-23",
            "renglones": [
                {"ref": "F-2026", "concepto": "HOTEL", "centro_id": cid_426006, "producto": "YI"},
                {
                    "ref": "F-2027",
                    "concepto": "HOTEL",
                    "centro_id": cid_426006,
                    "producto": "YI",
                    "fecha": "2027-01-15",
                },
            ],
        },
        headers=headers_auth,
    )
    assert resp_res.status_code == 200
    por_ref = {r["ref"]: r for r in resp_res.json()["renglones"]}

    assert por_ref["F-2026"]["segmentos"]["canal"] == "998"
    assert por_ref["F-2027"]["segmentos"]["canal"] == "999"