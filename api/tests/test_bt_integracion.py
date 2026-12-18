import time
from fastapi.testclient import TestClient
from sqlalchemy import text
from app.core.database import SessionLocal
from tests.firmas import token


def _obtener_centro_con_s21_unico() -> tuple[int, str, str]:
    with SessionLocal() as db:
        row = db.execute(
            text(
                """
                SELECT cc.centro_id, cc.codigo AS s21, arcs.codigo AS arcs
                FROM mc.centro_codigos cc
                INNER JOIN mc.centros c ON c.centro_id = cc.centro_id AND c.activo = 1
                INNER JOIN mc.centro_codigos arcs
                        ON arcs.centro_id = cc.centro_id
                       AND arcs.sistema = N'ARCS'
                       AND arcs.vigente_hasta IS NULL
                WHERE cc.sistema = N'S21'
                  AND cc.vigente_hasta IS NULL
                  AND cc.codigo IN (
                      SELECT codigo
                      FROM mc.centro_codigos
                      WHERE sistema = N'S21' AND vigente_hasta IS NULL
                      GROUP BY codigo
                      HAVING COUNT(DISTINCT centro_id) = 1
                  )
                ORDER BY cc.centro_id ASC
                """
            )
        ).first()
        assert row is not None, "Se requiere al menos un centro semilla con S21 único"
        return int(row.centro_id), str(row.s21), str(row.arcs)


def test_resolver_cadena_con_fallback_s21(
    client: TestClient, headers_auth: dict[str, str]
) -> None:
    centro_id, s21, arcs = _obtener_centro_con_s21_unico()

    payload = {
        "sistema": "BT",
        "fecha": "2026-11-23",
        "renglones": [
            {
                "ref": "S21-OK",
                "concepto": "HOTEL",
                "departamento_id": 999888,  # sin excepción en departamento_centro
                "s21": s21,
                "producto": "YI",
            },
            {
                "ref": "S21-NO-EXISTE",
                "concepto": "HOTEL",
                "s21": "ZZ999",
                "producto": "YI",
            },
        ],
    }

    resp = client.post("/v1/cadenas/resolver", json=payload, headers=headers_auth)
    assert resp.status_code == 200
    por_ref = {r["ref"]: r for r in resp.json()["renglones"]}

    assert por_ref["S21-OK"]["faltantes"] == []
    assert por_ref["S21-OK"]["centro"]["centro_id"] == centro_id
    assert por_ref["S21-OK"]["segmentos"]["arcs"] == arcs
    assert por_ref["S21-OK"]["cadena"] is not None

    assert por_ref["S21-NO-EXISTE"]["cadena"] is None
    assert por_ref["S21-NO-EXISTE"]["faltantes"][0]["codigo"] == "SIN_CENTRO"


def test_patch_centro_y_concurrencia_etag(
    client: TestClient, headers_auth: dict[str, str]
) -> None:
    centro_id, _, _ = _obtener_centro_con_s21_unico()

    resp_get = client.get(f"/v1/centros/{centro_id}", headers=headers_auth)
    assert resp_get.status_code == 200
    etag_original = resp_get.headers["ETag"]
    nombre_original = resp_get.json()["nombre"]

    # Actualizar nombre con ETag válido
    resp_patch = client.patch(
        f"/v1/centros/{centro_id}",
        json={"nombre": f"{nombre_original} (Test)"},
        headers={**headers_auth, "If-Match": etag_original},
    )
    assert resp_patch.status_code == 200
    assert resp_patch.json()["nombre"] == f"{nombre_original} (Test)"
    etag_nuevo = resp_patch.headers["ETag"]
    assert etag_nuevo != etag_original

    # Reutilizar ETag viejo debe devolver 412
    resp_stale = client.patch(
        f"/v1/centros/{centro_id}",
        json={"nombre": "No debería aplicar"},
        headers={**headers_auth, "If-Match": etag_original},
    )
    assert resp_stale.status_code == 412

    # Restaurar nombre original
    resp_restore = client.patch(
        f"/v1/centros/{centro_id}",
        json={"nombre": nombre_original},
        headers={**headers_auth, "If-Match": etag_nuevo},
    )
    assert resp_restore.status_code == 200
    assert resp_restore.json()["nombre"] == nombre_original


def test_cerrar_excepcion_departamento_centro(
    client: TestClient, headers_auth: dict[str, str]
) -> None:
    centro_id, s21, _ = _obtener_centro_con_s21_unico()
    dep_id = 800000 + (int(time.time()) % 100000)

    resp_alta = client.post(
        "/v1/departamentos-centro",
        json={
            "departamento_id": dep_id,
            "s21": s21,
            "centro_id": centro_id,
            "vigente_desde": "2026-06-01",
        },
        headers=headers_auth,
    )
    assert resp_alta.status_code == 201
    assert resp_alta.json()["vigente_hasta"] is None

    # Cerrar antes de vigente_desde -> 409
    resp_inv = client.post(
        f"/v1/departamentos-centro/{dep_id}/cerrar",
        json={"vigente_hasta": "2026-05-31"},
        headers=headers_auth,
    )
    assert resp_inv.status_code == 409

    # Cerrar correctamente
    resp_cierre = client.post(
        f"/v1/departamentos-centro/{dep_id}/cerrar",
        json={"vigente_hasta": "2026-06-30"},
        headers=headers_auth,
    )
    assert resp_cierre.status_code == 200
    assert resp_cierre.json()["vigente_hasta"] == "2026-06-30"

    # Cerrar de nuevo cuando ya no hay vigencia abierta -> 404
    resp_ya_cerrada = client.post(
        f"/v1/departamentos-centro/{dep_id}/cerrar",
        json={"vigente_hasta": "2026-07-31"},
        headers=headers_auth,
    )
    assert resp_ya_cerrada.status_code == 404


def test_cambios_companias_y_proyectos(
    client: TestClient, headers_auth: dict[str, str]
) -> None:
    for recurso in ("companias", "proyectos"):
        resp = client.get(
            f"/v1/{recurso}/cambios?desde=0x0000000000000000&limite=50",
            headers=headers_auth,
        )
        assert resp.status_code == 200
        body = resp.json()
        assert "cambios" in body
        assert body["siguiente"].startswith("0x")
        assert isinstance(body["hay_mas"], bool)


def test_producto_con_etag_y_usuario_de_origen(
    client: TestClient, headers_auth: dict[str, str]
) -> None:
    """BT lee el ETag de un GL para cambiarlo y manda quién lo cambió (claim usr del token)."""
    with SessionLocal() as db:
        codigo = db.execute(text("SELECT TOP 1 producto FROM mc.productos ORDER BY producto")).scalar_one()

    resp_get = client.get(f"/v1/productos/{codigo}", headers=headers_auth)
    assert resp_get.status_code == 200
    original = resp_get.json()
    etag = resp_get.headers["ETag"]

    try:
        resp_patch = client.patch(
            f"/v1/productos/{codigo}",
            json={"nombre": f"{original['nombre']} (Test)"},
            headers={"Authorization": f"Bearer {token(usr='J00853')}", "If-Match": etag},
        )
        assert resp_patch.status_code == 200
        with SessionLocal() as db:
            autor = db.execute(
                text("SELECT modificado_por FROM mc.productos WHERE producto = :c"), {"c": codigo}
            ).scalar_one()
        assert autor.endswith(":J00853")
    finally:  # se restaura aunque la prueba falle a la mitad
        vigente = client.get(f"/v1/productos/{codigo}", headers=headers_auth)
        resp_restore = client.patch(
            f"/v1/productos/{codigo}",
            json={"nombre": original["nombre"]},
            headers={**headers_auth, "If-Match": vigente.headers["ETag"]},
        )
    assert resp_restore.status_code == 200

    assert client.get("/v1/productos/NOEXISTE", headers=headers_auth).status_code == 404
    malo = client.get(f"/v1/productos/{codigo}", headers={"Authorization": f"Bearer {token(usr='J0 <x>')}"})
    assert malo.status_code == 401


def test_cambios_de_recursos_con_ruta_por_id(
    client: TestClient, headers_auth: dict[str, str]
) -> None:
    """/centros/{centro_id} y /productos/{codigo} no deben quedarse con /…/cambios (BT replica por aquí)."""
    for recurso in ("centros", "productos", "departamentos-centro", "conceptos", "cuentas"):
        resp = client.get(f"/v1/{recurso}/cambios", headers=headers_auth)
        assert resp.status_code == 200, recurso
        assert "cambios" in resp.json()
