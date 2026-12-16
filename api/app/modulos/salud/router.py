from fastapi import APIRouter, Depends, status
from sqlalchemy import text
from sqlalchemy.orm import Session
from app.core.database import get_db
from app.core.errores import ProblemException

router = APIRouter(tags=["Salud"])


@router.get("/salud")
def liveness() -> dict:
    return {"estado": "ok"}


@router.get("/salud/lista")
def readiness(db: Session = Depends(get_db)) -> dict:
    try:
        db.execute(text("SELECT 1"))
    except Exception as exc:
        raise ProblemException(
            status.HTTP_503_SERVICE_UNAVAILABLE,
            "Base de datos no disponible",
            "No fue posible establecer conexión con SQL Server.",
            "https://maestros/errores/bd-no-disponible",
        ) from exc

    return {
        "estado": "listo",
        "base_datos": "conectada",
        "ultima_revision_huecos": None,
    }