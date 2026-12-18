"""Autenticación de los sistemas que consumen maestros: tokens firmados con Ed25519 (decisión 2026-12-18).

Cada consumidor (p. ej. BT) tiene su par de llaves. La PRIVADA solo la tiene el consumidor y firma, en
cada petición, un JWT corto; maestros solo guarda la PÚBLICA y verifica la firma. Así, aunque alguien lea
la configuración de maestros, no puede hacerse pasar por un consumidor, y un token interceptado deja de
servir en segundos.

Configuración (CONSUMIDORES, separados por coma): `nombre:alcances:llave_publica`
  - alcances: `lectura`, `escritura` o `lectura+escritura`.
  - llave_publica: los 32 bytes de la llave pública Ed25519 en base64url (la genera `python -m app.core.llaves`).

Token: `Authorization: Bearer <JWT>` con alg EdDSA y
  - iss: el consumidor; aud: «maestros-contables»; iat y exp (vida máxima 5 minutos), jti.
  - scope (opcional): alcances pedidos; se conceden solo los que el consumidor tiene permitidos.
  - usr (opcional): quién hizo el cambio dentro del consumidor (el empleado de BT). Va firmado y solo
    sirve para la bitácora (modificado_por), nunca para permisos.
"""

import base64
import re
from dataclasses import dataclass
from functools import lru_cache

import jwt
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PublicKey
from fastapi import Security, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer

from app.core.config import settings
from app.core.errores import ProblemException

AUDIENCIA = "maestros-contables"
VIDA_MAXIMA_SEG = 300
HOLGURA_RELOJ_SEG = 30
_ALCANCES = {"lectura": "maestros.lectura", "escritura": "maestros.escritura"}
_NOMBRE = re.compile(r"^[a-z0-9][a-z0-9._-]{0,49}$")
_USUARIO = re.compile(r"^[A-Za-z0-9._@-]{1,50}$")

bearer_scheme = HTTPBearer(auto_error=False)


@dataclass
class IdentidadConsumidor:
    consumidor: str
    alcances: set[str]
    origen: str | None = None

    @property
    def usuario(self) -> str:
        """Lo que se guarda como autor: «consumidor:usuario» si el token lo trae."""
        return f"{self.consumidor}:{self.origen}"[:100] if self.origen else self.consumidor


@dataclass(frozen=True)
class _Consumidor:
    alcances: frozenset[str]
    llave: Ed25519PublicKey


def leer_consumidores(texto: str) -> dict[str, _Consumidor]:
    """CONSUMIDORES → {nombre: (alcances, llave)}. Un error de formato detiene el arranque."""
    salida: dict[str, _Consumidor] = {}
    for parte in (p.strip() for p in texto.split(",")):
        if not parte:
            continue
        try:
            nombre, alcances, llave = (x.strip() for x in parte.split(":"))
        except ValueError:
            raise ValueError("CONSUMIDORES: cada entrada es nombre:alcances:llave_publica") from None
        if not _NOMBRE.match(nombre) or nombre in salida:
            raise ValueError(f"CONSUMIDORES: nombre inválido o repetido ({nombre!r})")
        pedidos = set(alcances.split("+"))
        if not pedidos or not pedidos <= _ALCANCES.keys():
            raise ValueError(f"CONSUMIDORES: alcances de {nombre} deben ser lectura, escritura o lectura+escritura")
        crudo = base64.urlsafe_b64decode(llave + "=" * (-len(llave) % 4))
        if len(crudo) != 32:
            raise ValueError(f"CONSUMIDORES: la llave pública de {nombre} no es Ed25519 (32 bytes)")
        salida[nombre] = _Consumidor(frozenset(_ALCANCES[a] for a in pedidos), Ed25519PublicKey.from_public_bytes(crudo))
    return salida


@lru_cache
def consumidores() -> dict[str, _Consumidor]:
    return leer_consumidores(settings.consumidores)


def _rechazo(detalle: str) -> ProblemException:
    # El detalle técnico de la validación no se devuelve: solo qué hacer.
    return ProblemException(status.HTTP_401_UNAUTHORIZED, "No autenticado", detalle,
                            "https://maestros/errores/no-autenticado")


def autenticar_consumidor(
    bearer: HTTPAuthorizationCredentials | None = Security(bearer_scheme),
) -> IdentidadConsumidor:
    if not bearer or not bearer.credentials:
        raise _rechazo("Se requiere un token firmado en Authorization: Bearer.")
    token = bearer.credentials
    try:
        emisor = jwt.decode(token, options={"verify_signature": False}).get("iss")
    except jwt.PyJWTError:
        raise _rechazo("El token no es válido.") from None
    consumidor = consumidores().get(emisor) if isinstance(emisor, str) else None
    if consumidor is None:
        raise _rechazo("El token no es válido.")
    try:
        datos = jwt.decode(
            token, consumidor.llave, algorithms=["EdDSA"], audience=AUDIENCIA, issuer=emisor,
            leeway=HOLGURA_RELOJ_SEG, options={"require": ["exp", "iat", "iss", "aud", "jti"]},
        )
    except jwt.PyJWTError:
        raise _rechazo("El token no es válido o ya venció.") from None
    if int(datos["exp"]) - int(datos["iat"]) > VIDA_MAXIMA_SEG:
        raise _rechazo(f"El token no puede durar más de {VIDA_MAXIMA_SEG} segundos.")

    pedidos = datos.get("scope")
    alcances = set(consumidor.alcances)
    if isinstance(pedidos, str) and pedidos.strip():
        alcances &= set(pedidos.split())
    usuario = datos.get("usr")
    if usuario is not None and not (isinstance(usuario, str) and _USUARIO.match(usuario)):
        raise _rechazo("El usuario de origen del token no es válido.")
    return IdentidadConsumidor(consumidor=emisor, alcances=alcances, origen=usuario.upper() if usuario else None)
