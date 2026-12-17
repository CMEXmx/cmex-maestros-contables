from datetime import date
from typing import Literal
from pydantic import BaseModel, Field


class CentroCodigoVigencia(BaseModel):
    sistema: Literal["S21", "ARCS", "EDM"]
    codigo: str
    vigente_desde: date
    vigente_hasta: date | None


class CentroAtributoVigencia(BaseModel):
    grupo: str
    compania: str
    libro: str
    canal: str
    producto_omision: str | None
    proyecto_omision: str
    vigente_desde: date
    vigente_hasta: date | None


class CentroDetalle(BaseModel):
    centro_id: int
    nombre: str
    activo: bool
    codigos: list[CentroCodigoVigencia]
    atributos: list[CentroAtributoVigencia]


class PaginadoCentros(BaseModel):
    items: list[CentroDetalle]
    siguiente_cursor: str | None = None


class CentroAlta(BaseModel):
    nombre: str = Field(..., min_length=1, max_length=150)
    vigente_desde: date
    arcs: str = Field(..., pattern=r"^[0-9]{6}$")
    s21: str | None = Field(default=None, pattern=r"^[A-Za-z0-9]{5}$")
    edm: str | None = Field(default=None, max_length=20)
    grupo: str = Field(..., max_length=10)
    compania_id: int
    canal: str = Field(..., max_length=10)
    producto_omision: str | None = Field(default=None, max_length=10)
    proyecto_omision: str = Field(..., max_length=20)


class NuevaVigenciaCentro(BaseModel):
    vigente_desde: date
    arcs: str | None = Field(default=None, pattern=r"^[0-9]{6}$")
    s21: str | None = Field(default=None, pattern=r"^[A-Za-z0-9]{5}$")
    edm: str | None = Field(default=None, max_length=20)
    grupo: str | None = Field(default=None, max_length=10)
    compania_id: int | None = None
    canal: str | None = Field(default=None, max_length=10)
    producto_omision: str | None = Field(default=None, max_length=10)
    proyecto_omision: str | None = Field(default=None, max_length=20)


class CentroPatch(BaseModel):
    nombre: str | None = Field(default=None, min_length=1, max_length=150)
    activo: bool | None = None