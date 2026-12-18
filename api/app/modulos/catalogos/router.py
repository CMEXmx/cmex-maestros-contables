from datetime import date
from fastapi import APIRouter, Depends, Header, Query, Response, status
from sqlalchemy.orm import Session
from app.core.alcances import requerir_escritura, requerir_lectura
from app.core.database import get_db
from app.core.idempotencia import exigir_if_match
from app.core.seguridad import IdentidadConsumidor
from app.modulos.catalogos import repository
from app.modulos.catalogos.schemas import (
    CatalogoSimpleAlta,
    CatalogoSimpleItem,
    CatalogoSimplePatch,
    ConceptoConCuenta,
    PaginadoCatalogoSimple,
    PaginadoCompanias,
    PaginadoCuentas,
    CompaniaItem,
    ConceptoPatch,
    CuentaItem,
    CuentaPatch,
    CompaniaPatch
)

router = APIRouter(prefix="/v1", tags=["Catálogos"])


@router.get("/companias", response_model=PaginadoCompanias)
def get_companias(
    activos: bool = True,
    cursor: str | None = None,
    limite: int = Query(default=100, ge=1, le=500),
    db: Session = Depends(get_db),
    _: IdentidadConsumidor = Depends(requerir_lectura),
) -> PaginadoCompanias:
    items, sig = repository.listar_companias(db, activos, cursor, limite)
    return PaginadoCompanias(items=items, siguiente_cursor=sig)


@router.get("/grupos", response_model=PaginadoCatalogoSimple)
def get_grupos(
    activos: bool = True,
    cursor: str | None = None,
    limite: int = Query(default=100, ge=1, le=500),
    db: Session = Depends(get_db),
    _: IdentidadConsumidor = Depends(requerir_lectura),
) -> PaginadoCatalogoSimple:
    items, sig = repository.listar_catalogo_simple(db, "grupos", activos, cursor, limite)
    return PaginadoCatalogoSimple(items=items, siguiente_cursor=sig)


@router.get("/canales", response_model=PaginadoCatalogoSimple)
def get_canales(
    activos: bool = True,
    cursor: str | None = None,
    limite: int = Query(default=100, ge=1, le=500),
    db: Session = Depends(get_db),
    _: IdentidadConsumidor = Depends(requerir_lectura),
) -> PaginadoCatalogoSimple:
    items, sig = repository.listar_catalogo_simple(db, "canales", activos, cursor, limite)
    return PaginadoCatalogoSimple(items=items, siguiente_cursor=sig)


@router.get("/productos", response_model=PaginadoCatalogoSimple)
def get_productos(
    activos: bool = True,
    cursor: str | None = None,
    limite: int = Query(default=100, ge=1, le=500),
    db: Session = Depends(get_db),
    _: IdentidadConsumidor = Depends(requerir_lectura),
) -> PaginadoCatalogoSimple:
    items, sig = repository.listar_catalogo_simple(db, "productos", activos, cursor, limite)
    return PaginadoCatalogoSimple(items=items, siguiente_cursor=sig)


@router.post("/productos", response_model=CatalogoSimpleItem, status_code=status.HTTP_201_CREATED)
def post_producto(
    datos: CatalogoSimpleAlta,
    response: Response,
    idempotency_key: str | None = Header(default=None, alias="Idempotency-Key"),
    db: Session = Depends(get_db),
    identidad: IdentidadConsumidor = Depends(requerir_escritura),
) -> CatalogoSimpleItem:
    item, etag = repository.crear_producto(db, datos, identidad.usuario)
    response.headers["ETag"] = f'"{etag}"'
    return item


@router.get("/productos/{codigo}", response_model=CatalogoSimpleItem)
def get_producto(
    codigo: str,
    response: Response,
    db: Session = Depends(get_db),
    _: IdentidadConsumidor = Depends(requerir_lectura),
) -> CatalogoSimpleItem:
    item, etag = repository.obtener_producto(db, codigo)
    response.headers["ETag"] = f'"{etag}"'
    return item


@router.patch("/productos/{codigo}", response_model=CatalogoSimpleItem)
def patch_producto(
    codigo: str,
    datos: CatalogoSimplePatch,
    response: Response,
    version_esperada: bytes = Depends(exigir_if_match),
    db: Session = Depends(get_db),
    identidad: IdentidadConsumidor = Depends(requerir_escritura),
) -> CatalogoSimpleItem:
    item, etag = repository.actualizar_producto(
        db, codigo, datos, version_esperada, identidad.usuario
    )
    response.headers["ETag"] = f'"{etag}"'
    return item


@router.get("/proyectos", response_model=PaginadoCatalogoSimple)
def get_proyectos(
    activos: bool = True,
    cursor: str | None = None,
    limite: int = Query(default=100, ge=1, le=500),
    db: Session = Depends(get_db),
    _: IdentidadConsumidor = Depends(requerir_lectura),
) -> PaginadoCatalogoSimple:
    items, sig = repository.listar_catalogo_simple(db, "proyectos", activos, cursor, limite)
    return PaginadoCatalogoSimple(items=items, siguiente_cursor=sig)


@router.get("/cuentas", response_model=PaginadoCuentas)
def get_cuentas(
    vigentes_en: date | None = None,
    cursor: str | None = None,
    limite: int = Query(default=100, ge=1, le=500),
    db: Session = Depends(get_db),
    _: IdentidadConsumidor = Depends(requerir_lectura),
) -> PaginadoCuentas:
    fecha = vigentes_en or date.today()
    items, sig = repository.listar_cuentas(db, fecha, cursor, limite)
    return PaginadoCuentas(items=items, siguiente_cursor=sig)


@router.get("/conceptos")
def get_conceptos(
    sistema: str = Query(..., min_length=1),
    vigentes_en: date | None = None,
    db: Session = Depends(get_db),
    _: IdentidadConsumidor = Depends(requerir_lectura),
) -> dict[str, list[ConceptoConCuenta]]:
    fecha = vigentes_en or date.today()
    items = repository.listar_conceptos(db, sistema, fecha)
    return {"items": items}

@router.patch("/companias/{compania_id}", response_model=CompaniaItem)
def patch_compania(
    compania_id: int,
    datos: CompaniaPatch,
    response: Response,
    version_esperada: bytes = Depends(exigir_if_match),
    db: Session = Depends(get_db),
    identidad: IdentidadConsumidor = Depends(requerir_escritura),
) -> CompaniaItem:
    item, etag = repository.actualizar_compania(
        db, compania_id, datos, version_esperada, identidad.usuario
    )
    response.headers["ETag"] = f'"{etag}"'
    return item


@router.patch("/grupos/{codigo}", response_model=CatalogoSimpleItem)
def patch_grupo(
    codigo: str,
    datos: CatalogoSimplePatch,
    response: Response,
    version_esperada: bytes = Depends(exigir_if_match),
    db: Session = Depends(get_db),
    identidad: IdentidadConsumidor = Depends(requerir_escritura),
) -> CatalogoSimpleItem:
    item, etag = repository.actualizar_catalogo_simple(
        db, "grupos", codigo, datos, version_esperada, identidad.usuario
    )
    response.headers["ETag"] = f'"{etag}"'
    return item


@router.patch("/canales/{codigo}", response_model=CatalogoSimpleItem)
def patch_canal(
    codigo: str,
    datos: CatalogoSimplePatch,
    response: Response,
    version_esperada: bytes = Depends(exigir_if_match),
    db: Session = Depends(get_db),
    identidad: IdentidadConsumidor = Depends(requerir_escritura),
) -> CatalogoSimpleItem:
    item, etag = repository.actualizar_catalogo_simple(
        db, "canales", codigo, datos, version_esperada, identidad.usuario
    )
    response.headers["ETag"] = f'"{etag}"'
    return item


@router.patch("/proyectos/{codigo}", response_model=CatalogoSimpleItem)
def patch_proyecto(
    codigo: str,
    datos: CatalogoSimplePatch,
    response: Response,
    version_esperada: bytes = Depends(exigir_if_match),
    db: Session = Depends(get_db),
    identidad: IdentidadConsumidor = Depends(requerir_escritura),
) -> CatalogoSimpleItem:
    item, etag = repository.actualizar_catalogo_simple(
        db, "proyectos", codigo, datos, version_esperada, identidad.usuario
    )
    response.headers["ETag"] = f'"{etag}"'
    return item


@router.patch("/cuentas/{cuenta}", response_model=CuentaItem)
def patch_cuenta(
    cuenta: str,
    datos: CuentaPatch,
    response: Response,
    version_esperada: bytes = Depends(exigir_if_match),
    db: Session = Depends(get_db),
    identidad: IdentidadConsumidor = Depends(requerir_escritura),
) -> CuentaItem:
    item, etag = repository.actualizar_cuenta(
        db, cuenta, datos, version_esperada, identidad.usuario
    )
    response.headers["ETag"] = f'"{etag}"'
    return item


@router.patch("/conceptos/{sistema}/{concepto}", response_model=ConceptoConCuenta)
def patch_concepto(
    sistema: str,
    concepto: str,
    datos: ConceptoPatch,
    response: Response,
    version_esperada: bytes = Depends(exigir_if_match),
    db: Session = Depends(get_db),
    identidad: IdentidadConsumidor = Depends(requerir_escritura),
) -> ConceptoConCuenta:
    item, etag = repository.actualizar_concepto(
        db, sistema, concepto, datos, version_esperada, identidad.usuario
    )
    response.headers["ETag"] = f'"{etag}"'
    return item