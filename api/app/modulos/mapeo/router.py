from datetime import date
from fastapi import APIRouter, Depends, Query, status
from sqlalchemy.orm import Session
from app.core.alcances import requerir_escritura, requerir_lectura
from app.core.database import get_db
from app.core.seguridad import IdentidadConsumidor
from app.modulos.catalogos.schemas import ConceptoConCuenta
from app.modulos.mapeo import repository
from app.modulos.mapeo.schemas import (
    DepartamentoCentroAlta,
    DepartamentoCentroCierre,
    DepartamentoCentroItem,
    MesCerradoAlta,
    MesCerradoItem,
    PaginadoDepartamentosCentro,
    ReglaImputacionAlta,
)

router = APIRouter(prefix="/v1", tags=["Centros y Mapeo"])


@router.get("/departamentos-centro", response_model=PaginadoDepartamentosCentro)
def get_departamentos_centro(
    vigentes_en: date | None = None,
    cursor: str | None = None,
    limite: int = Query(default=100, ge=1, le=500),
    db: Session = Depends(get_db),
    _: IdentidadConsumidor = Depends(requerir_lectura),
) -> PaginadoDepartamentosCentro:
    fecha = vigentes_en or date.today()
    items, sig = repository.listar_departamentos_centro(db, fecha, cursor, limite)
    return PaginadoDepartamentosCentro(items=items, siguiente_cursor=sig)


@router.post(
    "/departamentos-centro",
    response_model=DepartamentoCentroItem,
    status_code=status.HTTP_201_CREATED,
)
def post_departamento_centro(
    datos: DepartamentoCentroAlta,
    db: Session = Depends(get_db),
    identidad: IdentidadConsumidor = Depends(requerir_escritura),
) -> DepartamentoCentroItem:
    return repository.registrar_departamento_centro(db, datos, identidad.consumidor)


@router.post(
    "/departamentos-centro/{departamento_id}/cerrar",
    response_model=DepartamentoCentroItem,
)
def post_cerrar_departamento_centro(
    departamento_id: int,
    datos: DepartamentoCentroCierre,
    db: Session = Depends(get_db),
    identidad: IdentidadConsumidor = Depends(requerir_escritura),
) -> DepartamentoCentroItem:
    return repository.cerrar_departamento_centro(
        db, departamento_id, datos, identidad.consumidor
    )


@router.post(
    "/reglas-imputacion",
    response_model=ConceptoConCuenta,
    status_code=status.HTTP_201_CREATED,
)
def post_regla_imputacion(
    datos: ReglaImputacionAlta,
    db: Session = Depends(get_db),
    identidad: IdentidadConsumidor = Depends(requerir_escritura),
) -> ConceptoConCuenta:
    return repository.registrar_regla_imputacion(db, datos, identidad.consumidor)


@router.post(
    "/meses-cerrados",
    response_model=MesCerradoItem,
    status_code=status.HTTP_201_CREATED,
    tags=["Administración"],
)
def post_mes_cerrado(
    datos: MesCerradoAlta,
    db: Session = Depends(get_db),
    identidad: IdentidadConsumidor = Depends(requerir_escritura),
) -> MesCerradoItem:
    return repository.cerrar_mes(db, datos, identidad.consumidor)