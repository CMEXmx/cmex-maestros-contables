import json
from fastapi import Header, status
from sqlalchemy import text
from sqlalchemy.orm import Session
from app.core.database import version_hex_a_bytes
from app.core.errores import ProblemException


def exigir_if_match(if_match: str | None = Header(default=None, alias="If-Match")) -> bytes:
    if not if_match:
        raise ProblemException(
            status.HTTP_428_PRECONDITION_REQUIRED,
            "Encabezado If-Match requerido",
            "Debe enviar el encabezado If-Match con el ETag vigente del recurso.",
            "https://maestros/errores/if-match-requerido",
        )
    try:
        return version_hex_a_bytes(if_match)
    except ValueError as exc:
        raise ProblemException(
            status.HTTP_400_BAD_REQUEST,
            "ETag mal formado",
            "El valor de If-Match no tiene un formato hexadecimal válido.",
            "https://maestros/errores/etag-mal-formado",
        ) from exc


def buscar_respuesta_idempotente(
    db: Session,
    llave: str | None,
    consumidor: str,
    ruta: str,
) -> tuple[int, dict] | None:
    if not llave:
        return None
    row = db.execute(
        text(
            "SELECT codigo_estado, respuesta_json FROM mc.idempotencia "
            "WHERE llave = :llave AND consumidor = :consumidor AND ruta = :ruta"
        ),
        {"llave": llave, "consumidor": consumidor, "ruta": ruta},
    ).first()
    if row:
        return int(row.codigo_estado), json.loads(row.respuesta_json)
    return None