from datetime import date
from pydantic import BaseModel, Field


class CatalogoSimpleItem(BaseModel):
    codigo: str
    nombre: str
    activo: bool


class CatalogoSimpleAlta(BaseModel):
    codigo: str = Field(..., min_length=1, max_length=20)
    nombre: str = Field(..., min_length=1, max_length=150)


class CatalogoSimplePatch(BaseModel):
    nombre: str | None = Field(default=None, min_length=1, max_length=150)
    activo: bool | None = None


class PaginadoCatalogoSimple(BaseModel):
    items: list[CatalogoSimpleItem]
    siguiente_cursor: str | None = None


class CompaniaItem(BaseModel):
    compania_id: int
    libro: str
    codigo: str
    nombre: str
    activa: bool


class CompaniaPatch(BaseModel):
    nombre: str | None = Field(default=None, min_length=1, max_length=150)
    activa: bool | None = None


class PaginadoCompanias(BaseModel):
    items: list[CompaniaItem]
    siguiente_cursor: str | None = None


class CuentaItem(BaseModel):
    cuenta: str
    nombre: str
    vigente_desde: date
    vigente_hasta: date | None


class CuentaPatch(BaseModel):
    nombre: str | None = Field(default=None, min_length=1, max_length=150)
    vigente_desde: date | None = None
    vigente_hasta: date | None = None


class PaginadoCuentas(BaseModel):
    items: list[CuentaItem]
    siguiente_cursor: str | None = None


class ConceptoConCuenta(BaseModel):
    sistema: str
    concepto: str
    nombre: str
    activo: bool
    cuenta_vigente: str | None = None
    vigente_desde: date | None = None
    vigente_hasta: date | None = None


class ConceptoPatch(BaseModel):
    nombre: str | None = Field(default=None, min_length=1, max_length=150)
    activo: bool | None = None