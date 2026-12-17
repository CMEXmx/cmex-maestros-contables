from sqlalchemy import text
from sqlalchemy.orm import Session
from app.core.database import bytes_a_version_hex, version_hex_a_bytes


def _consultar_catalogo_cambios(
    db: Session,
    tabla: str,
    col_pk: str,
    desde_bytes: bytes,
    limite: int,
) -> tuple[list[dict], str, bool]:
    sql = f"""
        SELECT TOP (:limite)
               {col_pk} AS codigo, nombre, activo, version
        FROM {tabla}
        WHERE version > :desde
        ORDER BY version ASC
    """
    rows = db.execute(text(sql), {"desde": desde_bytes, "limite": limite + 1}).all()
    hay_mas = len(rows) > limite
    recorte = rows[:limite]

    cambios = [
        {
            "codigo": r.codigo,
            "eliminado": False,
            "nombre": r.nombre,
            "activo": bool(r.activo),
        }
        for r in recorte
    ]
    siguiente = bytes_a_version_hex(recorte[-1].version) if recorte else bytes_a_version_hex(desde_bytes)
    return cambios, siguiente, hay_mas


def _consultar_companias_cambios(
    db: Session,
    desde_bytes: bytes,
    limite: int,
) -> tuple[list[dict], str, bool]:
    rows = db.execute(
        text(
            """
            SELECT TOP (:limite)
                   compania_id, libro, codigo, nombre, activa, version
            FROM mc.companias
            WHERE version > :desde
            ORDER BY version ASC
            """
        ),
        {"desde": desde_bytes, "limite": limite + 1},
    ).all()
    hay_mas = len(rows) > limite
    recorte = rows[:limite]

    cambios = [
        {
            "compania_id": r.compania_id,
            "eliminado": False,
            "libro": r.libro,
            "codigo": r.codigo,
            "nombre": r.nombre,
            "activa": bool(r.activa),
        }
        for r in recorte
    ]
    siguiente = bytes_a_version_hex(recorte[-1].version) if recorte else bytes_a_version_hex(desde_bytes)
    return cambios, siguiente, hay_mas


def _consultar_cuentas_cambios(
    db: Session,
    desde_bytes: bytes,
    limite: int,
) -> tuple[list[dict], str, bool]:
    rows = db.execute(
        text(
            """
            SELECT TOP (:limite)
                   cuenta, nombre, vigente_desde, vigente_hasta, version
            FROM mc.cuentas
            WHERE version > :desde
            ORDER BY version ASC
            """
        ),
        {"desde": desde_bytes, "limite": limite + 1},
    ).all()
    hay_mas = len(rows) > limite
    recorte = rows[:limite]

    cambios = [
        {
            "cuenta": r.cuenta,
            "eliminado": False,
            "nombre": r.nombre,
            "vigente_desde": r.vigente_desde.isoformat(),
            "vigente_hasta": r.vigente_hasta.isoformat() if r.vigente_hasta else None,
        }
        for r in recorte
    ]
    siguiente = bytes_a_version_hex(recorte[-1].version) if recorte else bytes_a_version_hex(desde_bytes)
    return cambios, siguiente, hay_mas


def _consultar_conceptos_cambios(
    db: Session,
    desde_bytes: bytes,
    limite: int,
) -> tuple[list[dict], str, bool]:
    # Detecta cambios tanto en mc.conceptos como en sus reglas de imputación
    rows = db.execute(
        text(
            """
            SELECT TOP (:limite)
                   c.sistema, c.concepto, c.nombre, c.activo,
                   CASE WHEN c.version >= COALESCE(r_max.max_ver, 0x0000000000000000)
                        THEN c.version ELSE r_max.max_ver END AS version_efectiva
            FROM mc.conceptos c
            OUTER APPLY (
                SELECT MAX(version) AS max_ver
                FROM mc.reglas_imputacion r
                WHERE r.sistema = c.sistema AND r.concepto = c.concepto
            ) r_max
            WHERE c.version > :desde OR r_max.max_ver > :desde
            ORDER BY version_efectiva ASC
            """
        ),
        {"desde": desde_bytes, "limite": limite + 1},
    ).all()
    hay_mas = len(rows) > limite
    recorte = rows[:limite]

    cambios = []
    for r in recorte:
        reglas = db.execute(
            text(
                """
                SELECT cuenta, vigente_desde, vigente_hasta
                FROM mc.reglas_imputacion
                WHERE sistema = :sis AND concepto = :conc
                ORDER BY vigente_desde ASC
                """
            ),
            {"sis": r.sistema, "conc": r.concepto},
        ).all()
        cambios.append(
            {
                "sistema": r.sistema,
                "concepto": r.concepto,
                "eliminado": False,
                "nombre": r.nombre,
                "activo": bool(r.activo),
                "reglas": [
                    {
                        "cuenta": reg.cuenta,
                        "vigente_desde": reg.vigente_desde.isoformat(),
                        "vigente_hasta": reg.vigente_hasta.isoformat() if reg.vigente_hasta else None,
                    }
                    for reg in reglas
                ],
            }
        )

    siguiente = (
        bytes_a_version_hex(recorte[-1].version_efectiva)
        if recorte
        else bytes_a_version_hex(desde_bytes)
    )
    return cambios, siguiente, hay_mas


def _consultar_departamentos_cambios(
    db: Session,
    desde_bytes: bytes,
    limite: int,
) -> tuple[list[dict], str, bool]:
    rows = db.execute(
        text(
            """
            SELECT TOP (:limite)
                   departamento_id, s21, centro_id, vigente_desde, vigente_hasta, version
            FROM mc.departamento_centro
            WHERE version > :desde
            ORDER BY version ASC
            """
        ),
        {"desde": desde_bytes, "limite": limite + 1},
    ).all()
    hay_mas = len(rows) > limite
    recorte = rows[:limite]

    cambios = [
        {
            "departamento_id": r.departamento_id,
            "eliminado": False,
            "s21": r.s21,
            "centro_id": r.centro_id,
            "vigente_desde": r.vigente_desde.isoformat(),
            "vigente_hasta": r.vigente_hasta.isoformat() if r.vigente_hasta else None,
        }
        for r in recorte
    ]
    siguiente = bytes_a_version_hex(recorte[-1].version) if recorte else bytes_a_version_hex(desde_bytes)
    return cambios, siguiente, hay_mas


def _consultar_centros_cambios(
    db: Session,
    desde_bytes: bytes,
    limite: int,
) -> tuple[list[dict], str, bool]:
    rows = db.execute(
        text(
            """
            SELECT TOP (:limite)
                   c.centro_id, c.nombre, c.activo, c.version
            FROM mc.centros c
            WHERE c.version > :desde
            ORDER BY c.version ASC
            """
        ),
        {"desde": desde_bytes, "limite": limite + 1},
    ).all()
    hay_mas = len(rows) > limite
    recorte = rows[:limite]

    cambios = []
    for c in recorte:
        codigos = db.execute(
            text(
                """
                SELECT sistema, codigo, vigente_desde, vigente_hasta
                FROM mc.centro_codigos
                WHERE centro_id = :cid
                ORDER BY sistema ASC, vigente_desde ASC
                """
            ),
            {"cid": c.centro_id},
        ).all()

        atributos = db.execute(
            text(
                """
                SELECT ca.grupo, ca.canal, ca.producto_omision, comp.codigo AS compania,
                       ca.proyecto_omision, ca.vigente_desde, ca.vigente_hasta
                FROM mc.centro_atributos ca
                INNER JOIN mc.companias comp ON comp.compania_id = ca.compania_id
                WHERE ca.centro_id = :cid
                ORDER BY ca.vigente_desde ASC
                """
            ),
            {"cid": c.centro_id},
        ).all()

        cambios.append(
            {
                "centro_id": c.centro_id,
                "eliminado": False,
                "nombre": c.nombre,
                "activo": bool(c.activo),
                "codigos": [
                    {
                        "sistema": cod.sistema,
                        "codigo": cod.codigo,
                        "vigente_desde": cod.vigente_desde.isoformat(),
                        "vigente_hasta": cod.vigente_hasta.isoformat() if cod.vigente_hasta else None,
                    }
                    for cod in codigos
                ],
                "atributos": [
                    {
                        "grupo": atr.grupo,
                        "canal": atr.canal,
                        "producto_omision": atr.producto_omision,
                        "compania": atr.compania,
                        "proyecto_omision": atr.proyecto_omision,
                        "vigente_desde": atr.vigente_desde.isoformat(),
                        "vigente_hasta": atr.vigente_hasta.isoformat() if atr.vigente_hasta else None,
                    }
                    for atr in atributos
                ],
            }
        )

    siguiente = bytes_a_version_hex(recorte[-1].version) if recorte else bytes_a_version_hex(desde_bytes)
    return cambios, siguiente, hay_mas


def obtener_cambios_recurso(
    db: Session,
    recurso: str,
    desde_hex: str,
    limite: int,
) -> tuple[list[dict], str, bool]:
    desde_bytes = version_hex_a_bytes(desde_hex)

    if recurso == "centros":
        return _consultar_centros_cambios(db, desde_bytes, limite)
    if recurso == "departamentos-centro":
        return _consultar_departamentos_cambios(db, desde_bytes, limite)
    if recurso == "companias":
        return _consultar_companias_cambios(db, desde_bytes, limite)
    if recurso == "cuentas":
        return _consultar_cuentas_cambios(db, desde_bytes, limite)
    if recurso == "conceptos":
        return _consultar_conceptos_cambios(db, desde_bytes, limite)

    mapa_catalogos = {
        "canales": ("mc.canales", "canal"),
        "grupos": ("mc.grupos", "grupo"),
        "productos": ("mc.productos", "producto"),
        "proyectos": ("mc.proyectos", "proyecto"),
    }
    tabla, col_pk = mapa_catalogos[recurso]
    return _consultar_catalogo_cambios(db, tabla, col_pk, desde_bytes, limite)