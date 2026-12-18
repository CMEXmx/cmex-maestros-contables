"""Genera el par de llaves Ed25519 de un consumidor nuevo de maestros (o una llave nueva para rotarla).

    docker compose exec -T api python -m app.core.llaves <nombre> [lectura|escritura|lectura+escritura]

Escribe dos líneas:
  - LLAVE_PRIVADA=…  → SECRETA: se entrega solo al sistema consumidor (su .env). Maestros no la guarda.
  - CONSUMIDORES: …  → la entrada para el .env de maestros (nombre:alcances:llave pública; no es secreta).

Redirige la salida a un archivo para que la privada no quede en pantalla ni en el historial, y bórralo
en cuanto la entregues. BusinessTrip tiene su propio comando (app.core.maestros_llaves), que la escribe
directo en su .env.
"""

import base64
import sys

from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey

from app.core.seguridad import _ALCANCES, _NOMBRE


def _b64(datos: bytes) -> str:
    return base64.urlsafe_b64encode(datos).decode().rstrip("=")


def generar(nombre: str, alcances: str = "lectura") -> tuple[str, str]:
    """(llave privada para el consumidor, entrada para CONSUMIDORES)."""
    if not _NOMBRE.match(nombre):
        raise ValueError(f"Nombre de consumidor inválido: {nombre!r}")
    if not set(alcances.split("+")) <= _ALCANCES.keys():
        raise ValueError("Los alcances son lectura, escritura o lectura+escritura")
    llave = Ed25519PrivateKey.generate()
    privada = llave.private_bytes(serialization.Encoding.Raw, serialization.PrivateFormat.Raw,
                                  serialization.NoEncryption())
    publica = llave.public_key().public_bytes(serialization.Encoding.Raw, serialization.PublicFormat.Raw)
    return _b64(privada), f"{nombre}:{alcances}:{_b64(publica)}"


if __name__ == "__main__":
    if len(sys.argv) not in (2, 3):
        sys.exit("Uso: python -m app.core.llaves <nombre> [lectura|escritura|lectura+escritura]")
    try:
        privada, entrada = generar(sys.argv[1], sys.argv[2] if len(sys.argv) == 3 else "lectura")
    except ValueError as e:
        sys.exit(str(e))
    sys.stdout.write(f"LLAVE_PRIVADA={privada}\nCONSUMIDORES: {entrada}\n")
