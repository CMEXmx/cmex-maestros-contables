from datetime import date
from fastapi import status
from sqlalchemy import text
from sqlalchemy.orm import Session
from app.core.errores import ProblemException
from app.modulos.catalogos.schemas import (
    CatalogoSimpleAlta,
    CatalogoSimpleItem,
    CatalogoSimplePatch,
    CompaniaItem,
    ConceptoConCuenta,
    CuentaItem,
    CompaniaPatch,
    ConceptoPatch,
    CuentaPatch
)

_TABLAS_SIMPLE = {
    "grupos": ("mc.grupos", "grupo"),
    "canales": ("mc.canales", "canal"),
    "productos": ("mc.productos", "producto"),
    "proyectos": ("mc.proyectos", "proyecto"),
}


def listar_catalogo_simple(
    db: Session,
    recurso: str,
    activos: bool,
    cursor: str | None,
    limite: int,
) -> tuple[list[CatalogoSimpleItem], str | None]:
    tabla, col_pk = _TABLAS_SIMPLE[recurso]
    filtros = ["1=1"]
    params: dict = {"limite": limite + 1}

    if activos:
        filtros.append("activo = 1")
    if cursor:
        filtros.append(f"{col_pk} > :cursor")
        params["cursor"] = cursor

    sql = f"""
        SELECT TOP (:limite) {col_pk} AS codigo, nombre, activo
        FROM {tabla}
        WHERE {' AND '.join(filtros)}
        ORDER BY {col_pk} ASC
    """
    rows = db.execute(text(sql), params).all()
    hay_mas = len(rows) > limite
    items = [
        CatalogoSimpleItem(codigo=r.codigo, nombre=r.nombre, activo=bool(r.activo))
        for r in rows[:limite]
    ]
    siguiente = items[-1].codigo if hay_mas and items else None
    return items, siguiente


def listar_companias(
    db: Session,
    activos: bool,
    cursor: str | None,
    limite: int,
) -> tuple[list[CompaniaItem], str | None]:
    filtros = ["1=1"]
    params: dict = {"limite": limite + 1}

    if activos:
        filtros.append("activa = 1")
    if cursor:
        filtros.append("compania_id > :cursor")
        params["cursor"] = int(cursor)

    sql = f"""
        SELECT TOP (:limite) compania_id, libro, codigo, nombre, activa
        FROM mc.companias
        WHERE {' AND '.join(filtros)}
        ORDER BY compania_id ASC
    """
    rows = db.execute(text(sql), params).all()
    hay_mas = len(rows) > limite
    items = [
        CompaniaItem(
            compania_id=r.compania_id,
            libro=r.libro,
            codigo=r.codigo,
            nombre=r.nombre,
            activa=bool(r.activa),
        )
        for r in rows[:limite]
    ]
    siguiente = str(items[-1].compania_id) if hay_mas and items else None
    return items, siguiente


def listar_cuentas(
    db: Session,
    vigentes_en: date,
    cursor: str | None,
    limite: int,
) -> tuple[list[CuentaItem], str | None]:
    filtros = [
        "vigente_desde <= :fecha",
        "(vigente_hasta IS NULL OR vigente_hasta >= :fecha)",
    ]
    params: dict = {"fecha": vigentes_en, "limite": limite + 1}

    if cursor:
        filtros.append("cuenta > :cursor")
        params["cursor"] = cursor

    sql = f"""
        SELECT TOP (:limite) cuenta, nombre, vigente_desde, vigente_hasta
        FROM mc.cuentas
        WHERE {' AND '.join(filtros)}
        ORDER BY cuenta ASC
    """
    rows = db.execute(text(sql), params).all()
    hay_mas = len(rows) > limite
    items = [
        CuentaItem(
            cuenta=r.cuenta,
            nombre=r.nombre,
            vigente_desde=r.vigente_desde,
            vigente_hasta=r.vigente_hasta,
        )
        for r in rows[:limite]
    ]
    siguiente = items[-1].cuenta if hay_mas and items else None
    return items, siguiente


def listar_conceptos(
    db: Session,
    sistema: str,
    vigentes_en: date,
) -> list[ConceptoConCuenta]:
    sql = """
        SELECT c.sistema, c.concepto, c.nombre, c.activo,
               r.cuenta AS cuenta_vigente, r.vigente_desde, r.vigente_hasta
        FROM mc.conceptos c
        LEFT JOIN mc.reglas_imputacion r
               ON r.sistema = c.sistema
              AND r.concepto = c.concepto
              AND r.vigente_desde <= :fecha
              AND (r.vigente_hasta IS NULL OR r.vigente_hasta >= :fecha)
        WHERE c.sistema = :sistema
        ORDER BY c.concepto ASC
    """
    rows = db.execute(
        text(sql),
        {"sistema": sistema.strip().upper(), "fecha": vigentes_en},
    ).all()
    return [
        ConceptoConCuenta(
            sistema=r.sistema,
            concepto=r.concepto,
            nombre=r.nombre,
            activo=bool(r.activo),
            cuenta_vigente=r.cuenta_vigente,
            vigente_desde=r.vigente_desde,
            vigente_hasta=r.vigente_hasta,
        )
        for r in rows
    ]


def obtener_producto(db: Session, codigo: str) -> tuple[CatalogoSimpleItem, str]:
    """Un producto (GL) con su ETag, para cambiarlo después con If-Match."""
    row = db.execute(
        # La versión se convierte en SQL (como los procedimientos): el rowversion crudo no siempre llega como bytes.
        text("SELECT producto, nombre, activo, LOWER(CONVERT(VARCHAR(18), CAST(version AS BINARY(8)), 1)) AS version_hex"
             " FROM mc.productos WHERE producto = :codigo"),
        {"codigo": codigo.strip().upper()},
    ).first()
    if not row:
        raise ProblemException(
            status.HTTP_404_NOT_FOUND,
            "Producto no encontrado",
            f"No existe el producto {codigo.strip().upper()}.",
            "https://maestros/errores/no-encontrado",
        )
    item = CatalogoSimpleItem(codigo=row.producto, nombre=row.nombre, activo=bool(row.activo))
    return item, row.version_hex


def crear_producto(
    db: Session,
    datos: CatalogoSimpleAlta,
    usuario: str,
) -> tuple[CatalogoSimpleItem, str]:
    row = db.execute(
        text("EXEC mc.usp_crear_producto :codigo, :nombre, :usuario"),
        {"codigo": datos.codigo, "nombre": datos.nombre, "usuario": usuario},
    ).first()
    db.commit()
    item = CatalogoSimpleItem(codigo=row.codigo, nombre=row.nombre, activo=bool(row.activo))
    return item, row.version_hex


def actualizar_producto(
    db: Session,
    codigo: str,
    datos: CatalogoSimplePatch,
    version_esperada: bytes,
    usuario: str,
) -> tuple[CatalogoSimpleItem, str]:
    row = db.execute(
        text(
            "EXEC mc.usp_actualizar_producto "
            ":codigo, :nombre, :activo, :version_esperada, :usuario"
        ),
        {
            "codigo": codigo.strip().upper(),
            "nombre": datos.nombre,
            "activo": datos.activo,
            "version_esperada": version_esperada,
            "usuario": usuario,
        },
    ).first()
    db.commit()
    item = CatalogoSimpleItem(codigo=row.codigo, nombre=row.nombre, activo=bool(row.activo))
    return item, row.version_hex


_SP_PATCH_SIMPLE = {
    "grupos": "mc.usp_actualizar_grupo",
    "canales": "mc.usp_actualizar_canal",
    "productos": "mc.usp_actualizar_producto",
    "proyectos": "mc.usp_actualizar_proyecto",
}


def actualizar_catalogo_simple(
    db: Session,
    recurso: str,
    codigo: str,
    datos: CatalogoSimplePatch,
    version_esperada: bytes,
    usuario: str,
) -> tuple[CatalogoSimpleItem, str]:
    sp = _SP_PATCH_SIMPLE[recurso]
    row = db.execute(
        text(f"EXEC {sp} :codigo, :nombre, :activo, :version_esperada, :usuario"),
        {
            "codigo": codigo.strip().upper(),
            "nombre": datos.nombre,
            "activo": datos.activo,
            "version_esperada": version_esperada,
            "usuario": usuario,
        },
    ).first()
    db.commit()
    item = CatalogoSimpleItem(codigo=row.codigo, nombre=row.nombre, activo=bool(row.activo))
    return item, row.version_hex


def actualizar_compania(
    db: Session,
    compania_id: int,
    datos: CompaniaPatch,
    version_esperada: bytes,
    usuario: str,
) -> tuple[CompaniaItem, str]:
    row = db.execute(
        text(
            "EXEC mc.usp_actualizar_compania "
            ":compania_id, :nombre, :activa, :version_esperada, :usuario"
        ),
        {
            "compania_id": compania_id,
            "nombre": datos.nombre,
            "activa": datos.activa,
            "version_esperada": version_esperada,
            "usuario": usuario,
        },
    ).first()
    db.commit()
    item = CompaniaItem(
        compania_id=row.compania_id,
        libro=row.libro,
        codigo=row.codigo,
        nombre=row.nombre,
        activa=bool(row.activa),
    )
    return item, row.version_hex


def actualizar_cuenta(
    db: Session,
    cuenta: str,
    datos: CuentaPatch,
    version_esperada: bytes,
    usuario: str,
) -> tuple[CuentaItem, str]:
    limpiar_hasta = int("vigente_hasta" in datos.model_fields_set and datos.vigente_hasta is None)
    row = db.execute(
        text(
            "EXEC mc.usp_actualizar_cuenta "
            ":cuenta, :nombre, :vigente_desde, :vigente_hasta, :limpiar_vigente_hasta, "
            ":version_esperada, :usuario"
        ),
        {
            "cuenta": cuenta.strip(),
            "nombre": datos.nombre,
            "vigente_desde": datos.vigente_desde,
            "vigente_hasta": datos.vigente_hasta,
            "limpiar_vigente_hasta": limpiar_hasta,
            "version_esperada": version_esperada,
            "usuario": usuario,
        },
    ).first()
    db.commit()
    item = CuentaItem(
        cuenta=row.cuenta,
        nombre=row.nombre,
        vigente_desde=row.vigente_desde,
        vigente_hasta=row.vigente_hasta,
    )
    return item, row.version_hex


def actualizar_concepto(
    db: Session,
    sistema: str,
    concepto: str,
    datos: ConceptoPatch,
    version_esperada: bytes,
    usuario: str,
) -> tuple[ConceptoConCuenta, str]:
    row = db.execute(
        text(
            "EXEC mc.usp_actualizar_concepto "
            ":sistema, :concepto, :nombre, :activo, :version_esperada, :usuario"
        ),
        {
            "sistema": sistema.strip().upper(),
            "concepto": concepto.strip().upper(),
            "nombre": datos.nombre,
            "activo": datos.activo,
            "version_esperada": version_esperada,
            "usuario": usuario,
        },
    ).first()
    db.commit()
    item = ConceptoConCuenta(
        sistema=row.sistema,
        concepto=row.concepto,
        nombre=row.nombre,
        activo=bool(row.activo),
        cuenta_vigente=row.cuenta_vigente,
        vigente_desde=row.vigente_desde,
        vigente_hasta=row.vigente_hasta,
    )
    return item, row.version_hex