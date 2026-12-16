from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session
from app.core.alcances import requerir_lectura
from app.core.database import get_db
from app.core.seguridad import IdentidadConsumidor
from app.modulos.cambios.repository import obtener_cambios_recurso
from app.modulos.cambios.schemas import CambiosResponse, RecursoSincronizable

router = APIRouter(prefix="/v1", tags=["Sincronización"])


@router.get("/{recurso}/cambios", response_model=CambiosResponse)
def get_cambios(
    recurso: RecursoSincronizable,
    desde: str = Query(default="0x0000000000000000", pattern=r"^0x[0-9A-Fa-f]{16}$"),
    limite: int = Query(default=500, ge=1, le=1000),
    db: Session = Depends(get_db),
    _: IdentidadConsumidor = Depends(requerir_lectura),
) -> CambiosResponse:
    cambios, siguiente, hay_mas = obtener_cambios_recurso(db, recurso, desde, limite)
    return CambiosResponse(cambios=cambios, siguiente=siguiente, hay_mas=hay_mas)