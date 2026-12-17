from datetime import date
from fastapi import APIRouter, Depends, Query, Response, status
from sqlalchemy.orm import Session
from app.core.alcances import requerir_escritura, requerir_lectura
from app.core.database import get_db
from app.core.idempotencia import exigir_if_match
from app.core.seguridad import IdentidadConsumidor
from app.modulos.centros import repository
from app.modulos.centros.schemas import (
    CentroAlta,
    CentroDetalle,
    CentroPatch,
    NuevaVigenciaCentro,
    PaginadoCentros,
)

router = APIRouter(prefix="/v1/centros", tags=["Centros y Mapeo"])


@router.get("", response_model=PaginadoCentros)
def get_centros(
    vigentes_en: date | None = None,
    grupo: str | None = None,
    cursor: str | None = None,
    limite: int = Query(default=100, ge=1, le=500),
    db: Session = Depends(get_db),
    _: IdentidadConsumidor = Depends(requerir_lectura),
) -> PaginadoCentros:
    fecha = vigentes_en or date.today()
    items, sig = repository.listar_centros(db, fecha, grupo, cursor, limite)
    return PaginadoCentros(items=items, siguiente_cursor=sig)


@router.get("/{centro_id}", response_model=CentroDetalle)
def get_centro_detalle(
    centro_id: int,
    response: Response,
    db: Session = Depends(get_db),
    _: IdentidadConsumidor = Depends(requerir_lectura),
) -> CentroDetalle:
    detalle, etag = repository.obtener_centro_detalle(db, centro_id)
    response.headers["ETag"] = f'"{etag}"'
    return detalle


@router.post("", response_model=CentroDetalle, status_code=status.HTTP_201_CREATED)
def post_centro(
    datos: CentroAlta,
    response: Response,
    db: Session = Depends(get_db),
    identidad: IdentidadConsumidor = Depends(requerir_escritura),
) -> CentroDetalle:
    detalle, etag = repository.crear_centro(db, datos, identidad.consumidor)
    response.headers["ETag"] = f'"{etag}"'
    return detalle


@router.post(
    "/{centro_id}/vigencias",
    response_model=CentroDetalle,
    status_code=status.HTTP_201_CREATED,
)
def post_vigencia_centro(
    centro_id: int,
    datos: NuevaVigenciaCentro,
    response: Response,
    version_esperada: bytes = Depends(exigir_if_match),
    db: Session = Depends(get_db),
    identidad: IdentidadConsumidor = Depends(requerir_escritura),
) -> CentroDetalle:
    detalle, etag = repository.registrar_vigencia_centro(
        db, centro_id, datos, version_esperada, identidad.consumidor
    )
    response.headers["ETag"] = f'"{etag}"'
    return detalle


@router.patch("/{centro_id}", response_model=CentroDetalle)
def patch_centro(
    centro_id: int,
    datos: CentroPatch,
    response: Response,
    version_esperada: bytes = Depends(exigir_if_match),
    db: Session = Depends(get_db),
    identidad: IdentidadConsumidor = Depends(requerir_escritura),
) -> CentroDetalle:
    detalle, etag = repository.actualizar_centro(
        db, centro_id, datos, version_esperada, identidad.consumidor
    )
    response.headers["ETag"] = f'"{etag}"'
    return detalle