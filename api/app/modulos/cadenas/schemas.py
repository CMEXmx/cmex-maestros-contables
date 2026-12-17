from datetime import date
from typing import Literal
from pydantic import BaseModel, Field

CodigoFaltante = Literal[
    "SIN_CENTRO",
    "SIN_ARCS",
    "SIN_ATRIBUTOS",
    "GL_INVALIDO",
    "SIN_REGLA",
    "CUENTA_NO_VIGENTE",
]


class RenglonResolverInput(BaseModel):
    ref: str = Field(..., min_length=1, max_length=100)
    concepto: str = Field(..., min_length=1, max_length=30)
    departamento_id: int | None = None
    s21: str | None = Field(default=None, pattern=r"^[A-Za-z0-9]{5}$")
    centro_id: int | None = None
    producto: str | None = Field(default=None, max_length=10)
    fecha: date | None = None


class ResolverCadenasRequest(BaseModel):
    sistema: str = Field(..., min_length=1, max_length=20)
    fecha: date
    renglones: list[RenglonResolverInput] = Field(..., min_length=1, max_length=500)


class FaltanteItem(BaseModel):
    codigo: CodigoFaltante
    detalle: str


class SegmentosCadena(BaseModel):
    libro: str
    compania: str
    arcs: str
    cuenta: str
    producto: str
    canal: str
    proyecto: str


class CentroResueltoInfo(BaseModel):
    centro_id: int
    nombre: str
    s21: str | None
    grupo: str


class RenglonResolverOutput(BaseModel):
    ref: str
    cadena: str | None
    segmentos: SegmentosCadena | None
    centro: CentroResueltoInfo | None = None
    faltantes: list[FaltanteItem]


class ResolverCadenasResponse(BaseModel):
    version_maestros: str
    renglones: list[RenglonResolverOutput]