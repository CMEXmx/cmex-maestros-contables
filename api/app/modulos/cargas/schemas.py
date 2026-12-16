from typing import Literal
from pydantic import BaseModel

TipoCarga = Literal["ESTRUCTURA", "CUENTAS", "MAPEO"]
EstadoCarga = Literal["PREVIA", "APLICADA", "DESCARTADA"]


class ResumenCarga(BaseModel):
    leidas: int
    agrega: int
    cambia: int
    rechazadas: int


class RechazoFilaItem(BaseModel):
    fila: int
    motivo: str


class CargaPreview(BaseModel):
    carga_id: int
    tipo: TipoCarga
    estado: EstadoCarga
    archivo_hash: str
    resumen: ResumenCarga
    rechazos: list[RechazoFilaItem]