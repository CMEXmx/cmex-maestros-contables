"""Llaves y tokens de prueba. Módulo aparte de conftest: así hay UNA sola llave por corrida."""

import base64
import time
import uuid
from typing import Any

import jwt
from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey

from app.core import seguridad

# Consumidor de pruebas con su propio par de llaves (nunca el de un ambiente real).
LLAVE_PRUEBAS = Ed25519PrivateKey.generate()
_PUBLICA = LLAVE_PRUEBAS.public_key().public_bytes(serialization.Encoding.Raw, serialization.PublicFormat.Raw)
CONSUMIDORES_PRUEBAS = f"bt-pruebas:lectura+escritura:{base64.urlsafe_b64encode(_PUBLICA).decode().rstrip('=')}"


def token(llave: Ed25519PrivateKey = LLAVE_PRUEBAS, **datos: Any) -> str:
    """Token firmado como lo arma BT; `datos` cambia o agrega claims (usr, scope, exp…)."""
    ahora = int(time.time())
    claims = {"iss": "bt-pruebas", "aud": seguridad.AUDIENCIA, "iat": ahora, "exp": ahora + 60,
              "jti": str(uuid.uuid4()), **datos}
    return jwt.encode({k: v for k, v in claims.items() if v is not None}, llave, algorithm="EdDSA")
