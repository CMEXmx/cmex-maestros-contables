import io
from fastapi.testclient import TestClient
from openpyxl import Workbook


def _generar_excel_cuentas(filas: list[list]) -> bytes:
    wb = Workbook()
    ws = wb.active
    ws.append(["vigente_desde", "sistema", "concepto", "cuenta", "nombre_cuenta"])
    for fila in filas:
        ws.append(fila)
    buf = io.BytesIO()
    wb.save(buf)
    return buf.getvalue()


def test_carga_excel_rechaza_si_hay_errores_y_aplica_si_es_valida(
    client: TestClient, headers_auth: dict[str, str]
) -> None:
    excel_invalido = _generar_excel_cuentas([
        ["2026-06-01", "BT", "AUTOBUS", "1234", "Cuenta inválida"],
    ])
    resp_prev_err = client.post(
        "/v1/cargas",
        data={"tipo": "CUENTAS"},
        files={"archivo": ("cuentas_err.xlsx", excel_invalido, "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")},
        headers=headers_auth,
    )
    assert resp_prev_err.status_code == 201
    data_err = resp_prev_err.json()
    assert data_err["resumen"]["rechazadas"] == 1
    etag_err = resp_prev_err.headers["ETag"]

    resp_ap_err = client.post(
        f"/v1/cargas/{data_err['carga_id']}/aplicar",
        headers={**headers_auth, "If-Match": etag_err},
    )
    assert resp_ap_err.status_code == 409

    excel_valido = _generar_excel_cuentas([
        ["2026-06-01", "BT", "AUTOBUS", "63105001", "Transporte Terrestre"],
    ])
    resp_prev_ok = client.post(
        "/v1/cargas",
        data={"tipo": "CUENTAS"},
        files={"archivo": ("cuentas_ok.xlsx", excel_valido, "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")},
        headers=headers_auth,
    )
    assert resp_prev_ok.status_code == 201
    data_ok = resp_prev_ok.json()
    assert data_ok["resumen"]["rechazadas"] == 0
    etag_ok = resp_prev_ok.headers["ETag"]

    resp_ap_ok = client.post(
        f"/v1/cargas/{data_ok['carga_id']}/aplicar",
        headers={**headers_auth, "If-Match": etag_ok},
    )
    assert resp_ap_ok.status_code == 200
    assert resp_ap_ok.json()["estado"] == "APLICADA"
