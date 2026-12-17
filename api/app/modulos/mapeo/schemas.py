from datetime import date, datetime
from pydantic import BaseModel, Field


class DepartamentoCentroItem(BaseModel):
    departamento_id: int
    s21: str
    centro_id: int
    vigente_desde: date
    vigente_hasta: date | None


class PaginadoDepartamentosCentro(BaseModel):
    items: list[DepartamentoCentroItem]
    siguiente_cursor: str | None = None


class DepartamentoCentroAlta(BaseModel):
    departamento_id: int
    s21: str = Field(..., pattern=r"^[A-Za-z0-9]{5}$")
    centro_id: int
    vigente_desde: date


class DepartamentoCentroCierre(BaseModel):
    vigente_hasta: date


class ReglaImputacionAlta(BaseModel):
    sistema: str = Field(..., min_length=1, max_length=20)
    concepto: str = Field(..., min_length=1, max_length=30)
    cuenta: str = Field(..., pattern=r"^[0-9]{8}$")
    vigente_desde: date


class MesCerradoAlta(BaseModel):
    anio: int = Field(..., ge=2020, le=2100)
    mes: int = Field(..., ge=1, le=12)


class MesCerradoItem(BaseModel):
    anio: int
    mes: int
    cerrado_por: str
    cerrado_en: datetime