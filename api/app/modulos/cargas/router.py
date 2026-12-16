from fastapi import APIRouter, Depends, File, Form, Response, UploadFile, status
from sqlalchemy.orm import Session
from app.core.alcances import requerir_escritura
from app.core.database import get_db
from app.core.errores import ProblemException
from app.core.idempotencia import exigir_if_match
from app.core.seguridad import IdentidadConsumidor
from app.modulos.cargas import repository
from app.modulos.cargas.schemas import CargaPreview, TipoCarga

router = APIRouter(prefix="/v1/cargas", tags=["Cargas"])


@router.post("", response_model=CargaPreview, status_code=status.HTTP_201_CREATED)
async def post_carga(
    response: Response,
    tipo: TipoCarga = Form(...),
    archivo: UploadFile = File(...),
    db: Session = Depends(get_db),
    identidad: IdentidadConsumidor = Depends(requerir_escritura),
) -> CargaPreview:
    if not archivo.filename or not archivo.filename.lower().endswith(".xlsx"):
        raise ProblemException(
            status.HTTP_400_BAD_REQUEST,
            "Formato no soportado",
            "Solo se aceptan archivos Excel con extensión .xlsx.",
            "https://maestros/errores/formato-invalido",
        )

    contenido = await archivo.read()
    preview, etag = repository.registrar_y_previsualizar_carga(
        db, tipo, archivo.filename, contenido, identidad.consumidor
    )
    response.headers["ETag"] = f'"{etag}"'
    return preview


@router.get("/{carga_id}", response_model=CargaPreview)
def get_carga(
    carga_id: int,
    response: Response,
    db: Session = Depends(get_db),
    _: IdentidadConsumidor = Depends(requerir_escritura),
) -> CargaPreview:
    preview, etag = repository.obtener_preview_carga(db, carga_id)
    response.headers["ETag"] = f'"{etag}"'
    return preview


@router.post("/{carga_id}/aplicar", response_model=CargaPreview)
def post_aplicar_carga(
    carga_id: int,
    response: Response,
    version_esperada: bytes = Depends(exigir_if_match),
    db: Session = Depends(get_db),
    identidad: IdentidadConsumidor = Depends(requerir_escritura),
) -> CargaPreview:
    preview, etag = repository.aplicar_carga_transaccional(
        db, carga_id, version_esperada, identidad.consumidor
    )
    response.headers["ETag"] = f'"{etag}"'
    return preview