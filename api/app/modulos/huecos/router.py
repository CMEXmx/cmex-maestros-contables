from datetime import date
from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session
from app.core.alcances import requerir_lectura
from app.core.database import get_db
from app.core.seguridad import IdentidadConsumidor
from app.modulos.huecos.schemas import HuecosResponse
from app.modulos.huecos.service import detectar_huecos

router = APIRouter(prefix="/v1", tags=["Administración"])


@router.get("/huecos", response_model=HuecosResponse)
def get_huecos(
    vigentes_en: date | None = None,
    db: Session = Depends(get_db),
    _: IdentidadConsumidor = Depends(requerir_lectura),
) -> HuecosResponse:
    return detectar_huecos(db, vigentes_en)