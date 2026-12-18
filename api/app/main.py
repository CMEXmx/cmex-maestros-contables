from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from app.core.bitacora import BitacoraMiddleware
from app.core.config import settings
from app.core.errores import registrar_manejadores_errores
from app.core.seguridad import consumidores
from app.modulos.salud.router import router as salud_router
from app.modulos.catalogos.router import router as catalogos_router
from app.modulos.centros.router import router as centros_router
from app.modulos.mapeo.router import router as mapeo_router
from app.modulos.cadenas.router import router as cadenas_router
from app.modulos.cambios.router import router as cambios_router
from app.modulos.cargas.router import router as cargas_router
from app.modulos.huecos.router import router as huecos_router

es_produccion = settings.entorno.lower() == "produccion"

# Las llaves de los consumidores se validan al arrancar: un CONSUMIDORES mal escrito no levanta la API.
if es_produccion and not consumidores():
    raise RuntimeError("CONSUMIDORES está vacío: nadie podría usar la API.")

app = FastAPI(
    title="API Maestros Contables",
    version="1.0.0",
    docs_url=None if es_produccion else "/docs",
    redoc_url=None if es_produccion else "/redoc",
    openapi_url=None if es_produccion else "/openapi.json",
)

# Middlewares
app.add_middleware(BitacoraMiddleware)

if settings.cors_origenes:
    origenes = [o.strip() for o in settings.cors_origenes.split(",") if o.strip()]
    app.add_middleware(
        CORSMiddleware,
        allow_origins=origenes,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

# Manejadores de errores application/problem+json
registrar_manejadores_errores(app)

# Rutas activas
app.include_router(salud_router)
# Primero /{recurso}/cambios: si no, /centros/{centro_id} y /productos/{codigo} se quedan con «cambios».
app.include_router(cambios_router)
app.include_router(catalogos_router)
app.include_router(centros_router)
app.include_router(mapeo_router)
app.include_router(cadenas_router)
app.include_router(cargas_router)
app.include_router(huecos_router)