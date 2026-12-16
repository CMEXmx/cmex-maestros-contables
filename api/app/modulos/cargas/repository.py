import hashlib
from fastapi import status
from sqlalchemy import text
from sqlalchemy.orm import Session
from app.core.database import bytes_a_version_hex
from app.core.errores import ProblemException
from app.modulos.cargas.parser_excel import procesar_excel_a_staging
from app.modulos.cargas.schemas import CargaPreview, RechazoFilaItem, ResumenCarga

_TABLA_STAGING = {
    "ESTRUCTURA": "carga.estructura_staging",
    "CUENTAS": "carga.cuentas_staging",
    "MAPEO": "carga.mapeo_staging",
}


def obtener_preview_carga(db: Session, carga_id: int) -> tuple[CargaPreview, str]:
    cab = db.execute(
        text(
            """
            SELECT carga_id, tipo, estado, archivo_hash,
                   filas_leidas, filas_agrega, filas_cambia, filas_rechazadas,
                   version
            FROM mc.cargas
            WHERE carga_id = :cid
            """
        ),
        {"cid": carga_id},
    ).first()

    if not cab:
        raise ProblemException(
            status.HTTP_404_NOT_FOUND,
            "Carga no encontrada",
            f"No existe la carga con id {carga_id}.",
            "https://maestros/errores/no-encontrado",
        )

    tabla_stg = _TABLA_STAGING[cab.tipo]
    rechazos_rows = db.execute(
        text(
            f"""
            SELECT fila_excel, motivo_rechazo
            FROM {tabla_stg}
            WHERE carga_id = :cid AND accion = N'RECHAZADA'
            ORDER BY fila_excel ASC
            """
        ),
        {"cid": carga_id},
    ).all()

    preview = CargaPreview(
        carga_id=cab.carga_id,
        tipo=cab.tipo,
        estado=cab.estado,
        archivo_hash=cab.archivo_hash,
        resumen=ResumenCarga(
            leidas=cab.filas_leidas,
            agrega=cab.filas_agrega,
            cambia=cab.filas_cambia,
            rechazadas=cab.filas_rechazadas,
        ),
        rechazos=[
            RechazoFilaItem(fila=r.fila_excel, motivo=r.motivo_rechazo or "Error de validación")
            for r in rechazos_rows
        ],
    )
    return preview, bytes_a_version_hex(cab.version)


def registrar_y_previsualizar_carga(
    db: Session,
    tipo: str,
    nombre_archivo: str,
    contenido_bytes: bytes,
    usuario: str,
) -> tuple[CargaPreview, str]:
    archivo_hash = hashlib.sha256(contenido_bytes).hexdigest()

    row = db.execute(
        text("EXEC mc.usp_registrar_carga_cabecera :tipo, :nombre, :hash, :usuario"),
        {
            "tipo": tipo,
            "nombre": nombre_archivo[:255],
            "hash": archivo_hash,
            "usuario": usuario,
        },
    ).first()
    carga_id = int(row.carga_id)

    try:
        leidas, agrega, cambia, rechazadas = procesar_excel_a_staging(
            db, carga_id, tipo, contenido_bytes
        )
    except Exception as exc:
        db.rollback()
        raise ProblemException(
            status.HTTP_400_BAD_REQUEST,
            "Archivo Excel inválido",
            f"No fue posible leer la estructura del archivo Excel: {exc}",
            "https://maestros/errores/excel-invalido",
        ) from exc

    db.execute(
        text("EXEC mc.usp_actualizar_resumen_carga :cid, :leidas, :agrega, :cambia, :rechazadas"),
        {
            "cid": carga_id,
            "leidas": leidas,
            "agrega": agrega,
            "cambia": cambia,
            "rechazadas": rechazadas,
        },
    )
    db.commit()

    return obtener_preview_carga(db, carga_id)


def aplicar_carga_transaccional(
    db: Session,
    carga_id: int,
    version_esperada: bytes,
    usuario: str,
) -> tuple[CargaPreview, str]:
    db.execute(
        text("EXEC mc.usp_aplicar_carga :cid, :ver, :usuario"),
        {"cid": carga_id, "ver": version_esperada, "usuario": usuario},
    )
    db.commit()
    return obtener_preview_carga(db, carga_id)