from datetime import date
from sqlalchemy import create_engine, text
from sqlalchemy.orm import Session
from app.core.config import settings
from app.modulos.huecos.schemas import (
    CentroIncompletoItem,
    ConceptoSinReglaItem,
    DepartamentoSinCentroItem,
    HuecosResponse,
)


def _detectar_departamentos_employee_sin_centro(
    db: Session,
    fecha: date,
) -> list[DepartamentoSinCentroItem]:
    if not settings.employee_db_url:
        return []

    mapeados = {
        r.departamento_id
        for r in db.execute(
            text(
                """
                SELECT departamento_id
                FROM mc.departamento_centro
                WHERE vigente_desde <= :fecha
                  AND (vigente_hasta IS NULL OR vigente_hasta >= :fecha)
                """
            ),
            {"fecha": fecha},
        ).all()
    }

    emp_engine = create_engine(settings.employee_db_url, pool_pre_ping=True)
    try:
        with emp_engine.connect() as conn:
            rows = conn.execute(
                text("SELECT departamento_id, s21 FROM departamentos WHERE activo = 1")
            ).all()
            return [
                DepartamentoSinCentroItem(departamento_id=r.departamento_id, s21=r.s21)
                for r in rows
                if r.departamento_id not in mapeados
            ]
    finally:
        emp_engine.dispose()


def detectar_huecos(db: Session, fecha_corte: date | None = None) -> HuecosResponse:
    fecha = fecha_corte or date.today()

    deptos_sin_centro = _detectar_departamentos_employee_sin_centro(db, fecha)

    rows_sin_arcs = db.execute(
        text(
            """
            SELECT c.centro_id, c.nombre
            FROM mc.centros c
            WHERE c.activo = 1
              AND NOT EXISTS (
                  SELECT 1 FROM mc.centro_codigos cc
                  WHERE cc.centro_id = c.centro_id
                    AND cc.sistema = N'ARCS'
                    AND cc.vigente_desde <= :fecha
                    AND (cc.vigente_hasta IS NULL OR cc.vigente_hasta >= :fecha)
              )
            ORDER BY c.centro_id ASC
            """
        ),
        {"fecha": fecha},
    ).all()

    rows_sin_atributos = db.execute(
        text(
            """
            SELECT c.centro_id, c.nombre
            FROM mc.centros c
            WHERE c.activo = 1
              AND NOT EXISTS (
                  SELECT 1 FROM mc.centro_atributos ca
                  WHERE ca.centro_id = c.centro_id
                    AND ca.vigente_desde <= :fecha
                    AND (ca.vigente_hasta IS NULL OR ca.vigente_hasta >= :fecha)
              )
            ORDER BY c.centro_id ASC
            """
        ),
        {"fecha": fecha},
    ).all()

    rows_sin_regla = db.execute(
        text(
            """
            SELECT c.sistema, c.concepto
            FROM mc.conceptos c
            WHERE c.activo = 1
              AND NOT EXISTS (
                  SELECT 1 FROM mc.reglas_imputacion r
                  WHERE r.sistema = c.sistema
                    AND r.concepto = c.concepto
                    AND r.vigente_desde <= :fecha
                    AND (r.vigente_hasta IS NULL OR r.vigente_hasta >= :fecha)
              )
            ORDER BY c.sistema ASC, c.concepto ASC
            """
        ),
        {"fecha": fecha},
    ).all()

    return HuecosResponse(
        departamentos_sin_centro=deptos_sin_centro,
        centros_sin_arcs=[
            CentroIncompletoItem(centro_id=r.centro_id, nombre=r.nombre)
            for r in rows_sin_arcs
        ],
        centros_sin_atributos=[
            CentroIncompletoItem(centro_id=r.centro_id, nombre=r.nombre)
            for r in rows_sin_atributos
        ],
        conceptos_sin_regla=[
            ConceptoSinReglaItem(sistema=r.sistema, concepto=r.concepto)
            for r in rows_sin_regla
        ],
    )