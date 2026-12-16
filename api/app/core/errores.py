import re
from contextvars import ContextVar
from fastapi import FastAPI, Request, status
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from sqlalchemy.exc import DBAPIError

correlation_id_ctx: ContextVar[str] = ContextVar("correlation_id", default="")


class ProblemException(Exception):
    def __init__(
        self,
        status_code: int,
        title: str,
        detail: str,
        error_type: str = "about:blank",
    ) -> None:
        self.status_code = status_code
        self.title = title
        self.detail = detail
        self.error_type = error_type
        super().__init__(detail)


def _crear_problem_response(
    status_code: int,
    title: str,
    detail: str,
    error_type: str,
) -> JSONResponse:
    body = {
        "type": error_type,
        "title": title,
        "status": status_code,
        "detail": detail,
        "correlation_id": correlation_id_ctx.get() or None,
    }
    return JSONResponse(
        status_code=status_code,
        content=body,
        media_type="application/problem+json",
    )


def registrar_manejadores_errores(app: FastAPI) -> None:
    @app.exception_handler(ProblemException)
    async def handle_problem_exception(request: Request, exc: ProblemException) -> JSONResponse:
        return _crear_problem_response(exc.status_code, exc.title, exc.detail, exc.error_type)

    @app.exception_handler(RequestValidationError)
    async def handle_validation_error(request: Request, exc: RequestValidationError) -> JSONResponse:
        errores = "; ".join(
            f"{'.'.join(str(loc) for loc in e['loc'])}: {e['msg']}" for e in exc.errors()
        )
        return _crear_problem_response(
            status.HTTP_400_BAD_REQUEST,
            "Solicitud inválida",
            errores,
            "https://maestros/errores/validacion",
        )

    @app.exception_handler(DBAPIError)
    async def handle_dbapi_error(request: Request, exc: DBAPIError) -> JSONResponse:
        mensaje_raw = str(exc.orig) if exc.orig else str(exc)

        # Extraer códigos personalizados de SQL Server (50400, 50404, 50409, 50412)
        match = re.search(r"\((50400|50404|50409|50412)\)", mensaje_raw)
        if match:
            codigo_sql = int(match.group(1))
            http_status = codigo_sql - 50000
            # Limpiar prefijos ODBC de SQL Server
            detalle = mensaje_raw.split("]")[-1].strip().rstrip(").")
            titulos = {
                400: ("Regla de validación", "https://maestros/errores/regla-negocio"),
                404: ("Recurso no encontrado", "https://maestros/errores/no-encontrado"),
                409: ("Conflicto de negocio", "https://maestros/errores/conflicto"),
                412: ("Precondición fallida (ETag)", "https://maestros/errores/etag-invalido"),
            }
            titulo, tipo = titulos.get(http_status, ("Error de negocio", "about:blank"))
            if "mes está cerrado" in detalle.lower():
                titulo = "Mes cerrado"
                tipo = "https://maestros/errores/mes-cerrado"
            return _crear_problem_response(http_status, titulo, detalle, tipo)

        # Violación de índice único (ej. ARCS o EDM duplicado vigente)
        if "2601" in mensaje_raw or "2627" in mensaje_raw:
            return _crear_problem_response(
                status.HTTP_409_CONFLICT,
                "Registro duplicado",
                "Ya existe un registro vigente con la misma clave única (ARCS, EDM o catálogo).",
                "https://maestros/errores/duplicado",
            )

        return _crear_problem_response(
            status.HTTP_500_INTERNAL_SERVER_ERROR,
            "Error interno de base de datos",
            "Ocurrió un error al procesar la operación en SQL Server.",
            "https://maestros/errores/interno-bd",
        )