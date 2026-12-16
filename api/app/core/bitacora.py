import json
import logging
import time
import uuid
from fastapi import Request
from starlette.middleware.base import BaseHTTPMiddleware
from app.core.errores import correlation_id_ctx

logger = logging.getLogger("maestros.acceso")
logging.basicConfig(level=logging.INFO, format="%(message)s")


class BitacoraMiddleware(BaseHTTPMiddleware):
    async def dispatch(self, request: Request, call_next):
        corr_id = request.headers.get("X-Correlation-Id") or str(uuid.uuid4())
        token = correlation_id_ctx.set(corr_id)
        inicio = time.perf_counter()

        try:
            response = await call_next(request)
        finally:
            duracion_ms = round((time.perf_counter() - inicio) * 1000, 2)
            correlation_id_ctx.reset(token)

        response.headers["X-Correlation-Id"] = corr_id

        registro = {
            "evento": "http_request",
            "metodo": request.method,
            "ruta": request.url.path,
            "estado": response.status_code,
            "duracion_ms": duracion_ms,
            "correlation_id": corr_id,
        }
        logger.info(json.dumps(registro, ensure_ascii=False))
        return response