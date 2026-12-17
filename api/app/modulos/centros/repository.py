from datetime import date
from fastapi import status
from sqlalchemy import text
from sqlalchemy.orm import Session
from app.core.database import bytes_a_version_hex
from app.core.errores import ProblemException
from app.modulos.centros.schemas import (
    CentroAlta,
    CentroAtributoVigencia,
    CentroCodigoVigencia,
    CentroDetalle,
    CentroPatch,
    NuevaVigenciaCentro,
)


def obtener_centro_detalle(
    db: Session,
    centro_id: int,
    solo_vigentes_en: date | None = None,
) -> tuple[CentroDetalle, str]:
    c_row = db.execute(
        text(
            "SELECT centro_id, nombre, activo, version "
            "FROM mc.centros WHERE centro_id = :cid"
        ),
        {"cid": centro_id},
    ).first()

    if not c_row:
        raise ProblemException(
            status.HTTP_404_NOT_FOUND,
            "Centro no encontrado",
            f"No existe el centro con id {centro_id}.",
            "https://maestros/errores/no-encontrado",
        )

    filtro_fecha = ""
    params: dict = {"cid": centro_id}
    if solo_vigentes_en:
        filtro_fecha = " AND vigente_desde <= :fecha AND (vigente_hasta IS NULL OR vigente_hasta >= :fecha)"
        params["fecha"] = solo_vigentes_en

    cod_rows = db.execute(
        text(
            f"""
            SELECT sistema, codigo, vigente_desde, vigente_hasta
            FROM mc.centro_codigos
            WHERE centro_id = :cid {filtro_fecha}
            ORDER BY sistema ASC, vigente_desde DESC
            """
        ),
        params,
    ).all()

    filtro_fecha_ca = ""
    if solo_vigentes_en:
        filtro_fecha_ca = (
            " AND ca.vigente_desde <= :fecha "
            "AND (ca.vigente_hasta IS NULL OR ca.vigente_hasta >= :fecha)"
        )

    atr_rows = db.execute(
        text(
            f"""
            SELECT ca.grupo, comp.codigo AS compania, comp.libro, ca.canal,
                   ca.producto_omision, ca.proyecto_omision, ca.vigente_desde, ca.vigente_hasta
            FROM mc.centro_atributos ca
            INNER JOIN mc.companias comp ON comp.compania_id = ca.compania_id
            WHERE ca.centro_id = :cid {filtro_fecha_ca}
            ORDER BY ca.vigente_desde DESC
            """
        ),
        params,
    ).all()

    detalle = CentroDetalle(
        centro_id=c_row.centro_id,
        nombre=c_row.nombre,
        activo=bool(c_row.activo),
        codigos=[
            CentroCodigoVigencia(
                sistema=r.sistema,
                codigo=r.codigo,
                vigente_desde=r.vigente_desde,
                vigente_hasta=r.vigente_hasta,
            )
            for r in cod_rows
        ],
        atributos=[
            CentroAtributoVigencia(
                grupo=r.grupo,
                compania=r.compania,
                libro=r.libro,
                canal=r.canal,
                producto_omision=r.producto_omision,
                proyecto_omision=r.proyecto_omision,
                vigente_desde=r.vigente_desde,
                vigente_hasta=r.vigente_hasta,
            )
            for r in atr_rows
        ],
    )
    return detalle, bytes_a_version_hex(c_row.version)


def listar_centros(
    db: Session,
    vigentes_en: date,
    grupo: str | None,
    cursor: str | None,
    limite: int,
) -> tuple[list[CentroDetalle], str | None]:
    filtros = ["c.activo = 1"]
    params: dict = {"fecha": vigentes_en, "limite": limite + 1}

    if cursor:
        filtros.append("c.centro_id > :cursor")
        params["cursor"] = int(cursor)

    join_grupo = ""
    if grupo:
        join_grupo = """
            INNER JOIN mc.centro_atributos ca_f
                    ON ca_f.centro_id = c.centro_id
                   AND ca_f.grupo = :grupo
                   AND ca_f.vigente_desde <= :fecha
                   AND (ca_f.vigente_hasta IS NULL OR ca_f.vigente_hasta >= :fecha)
        """
        params["grupo"] = grupo.strip().upper()

    sql = f"""
        SELECT TOP (:limite) c.centro_id
        FROM mc.centros c
        {join_grupo}
        WHERE {' AND '.join(filtros)}
        ORDER BY c.centro_id ASC
    """
    rows = db.execute(text(sql), params).all()
    hay_mas = len(rows) > limite

    items = [
        obtener_centro_detalle(db, r.centro_id, solo_vigentes_en=vigentes_en)[0]
        for r in rows[:limite]
    ]
    siguiente = str(items[-1].centro_id) if hay_mas and items else None
    return items, siguiente


def crear_centro(
    db: Session,
    datos: CentroAlta,
    usuario: str,
) -> tuple[CentroDetalle, str]:
    row = db.execute(
        text(
            "EXEC mc.usp_crear_centro "
            ":nombre, :vigente_desde, :arcs, :s21, :edm, :grupo, "
            ":compania_id, :canal, :producto_omision, :proyecto_omision, :usuario"
        ),
        {
            "nombre": datos.nombre,
            "vigente_desde": datos.vigente_desde,
            "arcs": datos.arcs,
            "s21": datos.s21,
            "edm": datos.edm,
            "grupo": datos.grupo,
            "compania_id": datos.compania_id,
            "canal": datos.canal,
            "producto_omision": datos.producto_omision,
            "proyecto_omision": datos.proyecto_omision,
            "usuario": usuario,
        },
    ).first()
    db.commit()
    return obtener_centro_detalle(db, int(row.centro_id))


def registrar_vigencia_centro(
    db: Session,
    centro_id: int,
    datos: NuevaVigenciaCentro,
    version_esperada: bytes,
    usuario: str,
) -> tuple[CentroDetalle, str]:
    # Validar ETag actual antes de ejecutar
    actual = db.execute(
        text("SELECT centro_id FROM mc.centros WHERE centro_id = :cid AND version = :ver"),
        {"cid": centro_id, "ver": version_esperada},
    ).first()
    if not actual:
        raise ProblemException(
            status.HTTP_412_PRECONDITION_FAILED,
            "Precondición fallida (ETag)",
            "El centro no existe o fue modificado por otro usuario.",
            "https://maestros/errores/etag-invalido",
        )

    db.execute(
        text(
            "EXEC mc.usp_registrar_vigencia_centro "
            ":centro_id, :vigente_desde, :arcs, :s21, :edm, :grupo, "
            ":compania_id, :canal, :producto_omision, :proyecto_omision, :usuario"
        ),
        {
            "centro_id": centro_id,
            "vigente_desde": datos.vigente_desde,
            "arcs": datos.arcs,
            "s21": datos.s21,
            "edm": datos.edm,
            "grupo": datos.grupo,
            "compania_id": datos.compania_id,
            "canal": datos.canal,
            "producto_omision": datos.producto_omision,
            "proyecto_omision": datos.proyecto_omision,
            "usuario": usuario,
        },
    )
    db.commit()
    return obtener_centro_detalle(db, centro_id)


def actualizar_centro(
    db: Session,
    centro_id: int,
    datos: CentroPatch,
    version_esperada: bytes,
    usuario: str,
) -> tuple[CentroDetalle, str]:
    db.execute(
        text(
            "EXEC mc.usp_actualizar_centro "
            ":centro_id, :nombre, :activo, :version_esperada, :usuario"
        ),
        {
            "centro_id": centro_id,
            "nombre": datos.nombre,
            "activo": datos.activo,
            "version_esperada": version_esperada,
            "usuario": usuario,
        },
    ).first()
    db.commit()
    return obtener_centro_detalle(db, centro_id)