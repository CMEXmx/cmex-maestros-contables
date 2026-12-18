"""Tokens firmados con Ed25519 (core/seguridad.py): sin red ni base."""

import time

import pytest
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
from fastapi.testclient import TestClient

from app.core import seguridad
from app.core.config import settings
from tests.firmas import CONSUMIDORES_PRUEBAS, token

RUTA = "/v1/productos/NOEXISTE"  # requiere lectura; sin base responde 404/500, nunca 401 si el token vale


def _estado(client: TestClient, valor: str | None) -> int:
    headers = {"Authorization": f"Bearer {valor}"} if valor is not None else {}
    return client.get(RUTA, headers=headers).status_code


@pytest.mark.parametrize("valor", [
    None,
    "no-es-un-jwt",
    token(llave=Ed25519PrivateKey.generate()),  # firmado con otra llave
    token(iss="otro-sistema"),
    token(aud="otra-api"),
    token(exp=int(time.time()) - 120, iat=int(time.time()) - 180),  # vencido
    token(exp=int(time.time()) + 3600),  # dura más de 5 minutos
    token(jti=None),
    token(usr="J0 <x>"),
])
def test_rechaza(client: TestClient, valor: str | None) -> None:
    assert _estado(client, valor) == 401


def test_detalle_sin_datos_tecnicos(client: TestClient) -> None:
    cuerpo = client.get(RUTA, headers={"Authorization": f"Bearer {token(aud='otra')}"}).json()
    assert "audience" not in str(cuerpo).lower() and "signature" not in str(cuerpo).lower()


def test_alg_none_no_pasa(client: TestClient) -> None:
    import jwt

    falso = jwt.encode({"iss": "bt-pruebas", "aud": seguridad.AUDIENCIA, "iat": int(time.time()),
                        "exp": int(time.time()) + 60, "jti": "x"}, key=None, algorithm="none")
    assert _estado(client, falso) == 401


def test_scope_solo_reduce(monkeypatch: pytest.MonkeyPatch) -> None:
    solo_lectura = CONSUMIDORES_PRUEBAS.replace("lectura+escritura", "lectura")
    monkeypatch.setattr(settings, "consumidores", solo_lectura)
    seguridad.consumidores.cache_clear()
    from fastapi.security import HTTPAuthorizationCredentials

    def ident(t: str) -> seguridad.IdentidadConsumidor:
        return seguridad.autenticar_consumidor(HTTPAuthorizationCredentials(scheme="Bearer", credentials=t))

    assert ident(token(scope="maestros.lectura maestros.escritura")).alcances == {"maestros.lectura"}
    monkeypatch.setattr(settings, "consumidores", CONSUMIDORES_PRUEBAS)
    seguridad.consumidores.cache_clear()
    assert ident(token(scope="maestros.lectura")).alcances == {"maestros.lectura"}
    yo = ident(token(usr="j00853"))
    assert yo.usuario == "bt-pruebas:J00853"


@pytest.mark.parametrize("texto", [
    "bt:lectura",  # falta la llave
    "bt:todo:AAAA",  # alcance desconocido
    "bt:lectura:AAAA",  # llave que no es de 32 bytes
    "BT MAL:lectura:" + "A" * 43,
])
def test_configuracion_invalida(texto: str) -> None:
    with pytest.raises(ValueError):
        seguridad.leer_consumidores(texto)
