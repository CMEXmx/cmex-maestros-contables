from datetime import date
from sqlalchemy import text
from sqlalchemy.orm import Session
from app.modulos.catalogos.schemas import ConceptoConCuenta
from app.modulos.mapeo.schemas import (
    DepartamentoCentroAlta,
    DepartamentoCentroCierre,
    DepartamentoCentroItem,
    MesCerradoAlta,
    MesCerradoItem,
    ReglaImputacionAlta,
)


def listar_departamentos_centro(
    db: Session,
    vigentes_en: date,
    cursor: str | None,
    limite: int,
) -> tuple[list[DepartamentoCentroItem], str | None]:
    filtros = [
        "vigente_desde <= :fecha",
        "(vigente_hasta IS NULL OR vigente_hasta >= :fecha)",
    ]
    params: dict = {"fecha": vigentes_en, "limite": limite + 1}

    if cursor:
        filtros.append("departamento_id > :cursor")
        params["cursor"] = int(cursor)

    sql = f"""
        SELECT TOP (:limite) departamento_id, s21, centro_id, vigente_desde, vigente_hasta
        FROM mc.departamento_centro
        WHERE {' AND '.join(filtros)}
        ORDER BY departamento_id ASC
    """
    rows = db.execute(text(sql), params).all()
    hay_mas = len(rows) > limite
    items = [
        DepartamentoCentroItem(
            departamento_id=r.departamento_id,
            s21=r.s21,
            centro_id=r.centro_id,
            vigente_desde=r.vigente_desde,
            vigente_hasta=r.vigente_hasta,
        )
        for r in rows[:limite]
    ]
    siguiente = str(items[-1].departamento_id) if hay_mas and items else None
    return items, siguiente


def registrar_departamento_centro(
    db: Session,
    datos: DepartamentoCentroAlta,
    usuario: str,
) -> DepartamentoCentroItem:
    row = db.execute(
        text(
            "EXEC mc.usp_registrar_departamento_centro "
            ":departamento_id, :s21, :centro_id, :vigente_desde, :usuario"
        ),
        {
            "departamento_id": datos.departamento_id,
            "s21": datos.s21,
            "centro_id": datos.centro_id,
            "vigente_desde": datos.vigente_desde,
            "usuario": usuario,
        },
    ).first()
    db.commit()
    return DepartamentoCentroItem(
        departamento_id=row.departamento_id,
        s21=row.s21,
        centro_id=row.centro_id,
        vigente_desde=row.vigente_desde,
        vigente_hasta=row.vigente_hasta,
    )


def cerrar_departamento_centro(
    db: Session,
    departamento_id: int,
    datos: DepartamentoCentroCierre,
    usuario: str,
) -> DepartamentoCentroItem:
    row = db.execute(
        text(
            "EXEC mc.usp_cerrar_departamento_centro "
            ":departamento_id, :vigente_hasta, :usuario"
        ),
        {
            "departamento_id": departamento_id,
            "vigente_hasta": datos.vigente_hasta,
            "usuario": usuario,
        },
    ).first()
    db.commit()
    return DepartamentoCentroItem(
        departamento_id=row.departamento_id,
        s21=row.s21,
        centro_id=row.centro_id,
        vigente_desde=row.vigente_desde,
        vigente_hasta=row.vigente_hasta,
    )


def registrar_regla_imputacion(
    db: Session,
    datos: ReglaImputacionAlta,
    usuario: str,
) -> ConceptoConCuenta:
    sis = datos.sistema.strip().upper()
    conc = datos.concepto.strip().upper()

    db.execute(
        text(
            "EXEC mc.usp_registrar_regla_imputacion "
            ":sistema, :concepto, :cuenta, :vigente_desde, :usuario"
        ),
        {
            "sistema": sis,
            "concepto": conc,
            "cuenta": datos.cuenta,
            "vigente_desde": datos.vigente_desde,
            "usuario": usuario,
        },
    )
    db.commit()

    row = db.execute(
        text(
            """
            SELECT c.sistema, c.concepto, c.nombre, c.activo,
                   r.cuenta AS cuenta_vigente, r.vigente_desde, r.vigente_hasta
            FROM mc.conceptos c
            INNER JOIN mc.reglas_imputacion r
                    ON r.sistema = c.sistema AND r.concepto = c.concepto
            WHERE c.sistema = :sis AND c.concepto = :conc AND r.vigente_desde = :v_desde
            """
        ),
        {"sis": sis, "conc": conc, "v_desde": datos.vigente_desde},
    ).first()

    return ConceptoConCuenta(
        sistema=row.sistema,
        concepto=row.concepto,
        nombre=row.nombre,
        activo=bool(row.activo),
        cuenta_vigente=row.cuenta_vigente,
        vigente_desde=row.vigente_desde,
        vigente_hasta=row.vigente_hasta,
    )


def cerrar_mes(
    db: Session,
    datos: MesCerradoAlta,
    usuario: str,
) -> MesCerradoItem:
    row = db.execute(
        text("EXEC mc.usp_cerrar_mes :anio, :mes, :usuario"),
        {"anio": datos.anio, "mes": datos.mes, "usuario": usuario},
    ).first()
    db.commit()
    return MesCerradoItem(
        anio=row.anio,
        mes=row.mes,
        cerrado_por=row.cerrado_por,
        cerrado_en=row.cerrado_en,
    )