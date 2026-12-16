from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session
from app.core.alcances import requerir_lectura
from app.core.database import get_db
from app.core.seguridad import IdentidadConsumidor
from app.modulos.cadenas.schemas import ResolverCadenasRequest, ResolverCadenasResponse
from app.modulos.cadenas.service import resolver_lote_cadenas

router = APIRouter(prefix="/v1/cadenas", tags=["Cadenas"])


@router.post("/resolver", response_model=ResolverCadenasResponse)
def resolver_cadenas(
    solicitud: ResolverCadenasRequest,
    db: Session = Depends(get_db),
    _: IdentidadConsumidor = Depends(requerir_lectura),
) -> ResolverCadenasResponse:
    return resolver_lote_cadenas(db, solicitud)