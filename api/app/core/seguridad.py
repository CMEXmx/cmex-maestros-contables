import hashlib
import hmac
import re
from dataclasses import dataclass
import jwt
from jwt import PyJWKClient
from fastapi import Header, Security, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer, APIKeyHeader
from app.core.config import settings
from app.core.errores import ProblemException

bearer_scheme = HTTPBearer(auto_error=False)
api_key_scheme = APIKeyHeader(name="X-Api-Key", auto_error=False)

_jwks_client: PyJWKClient | None = None


def _get_jwks_client() -> PyJWKClient:
    global _jwks_client
    if _jwks_client is None:
        jwks_url = f"https://login.microsoftonline.com/{settings.entra_tenant_id}/discovery/v2.0/keys"
        _jwks_client = PyJWKClient(jwks_url, cache_keys=True)
    return _jwks_client


# Quién hizo el cambio dentro del sistema consumidor (p. ej. el número de empleado en BT). Solo se
# acepta de un consumidor ya autenticado y solo sirve para la bitácora (modificado_por), nunca para
# permisos: los alcances siguen siendo los del consumidor.
_USUARIO_ORIGEN = re.compile(r"^[A-Za-z0-9._@-]{1,50}$")


@dataclass
class IdentidadConsumidor:
    consumidor: str
    alcances: set[str]
    origen: str | None = None

    @property
    def usuario(self) -> str:
        """Lo que se guarda como autor: «consumidor:usuario» si el consumidor lo mandó."""
        return f"{self.consumidor}:{self.origen}"[:100] if self.origen else self.consumidor


def _origen(valor: str | None) -> str | None:
    if valor is None or not valor.strip():
        return None
    if not _USUARIO_ORIGEN.match(valor.strip()):
        raise ProblemException(
            status.HTTP_400_BAD_REQUEST,
            "X-Usuario-Origen inválido",
            "X-Usuario-Origen solo admite letras, números y . _ @ - (máximo 50).",
            "https://maestros/errores/usuario-origen-invalido",
        )
    return valor.strip().upper()


def _parsear_llaves_configuradas() -> dict[str, str]:
    resultado: dict[str, str] = {}
    if not settings.api_llaves_hash:
        return resultado
    for par in settings.api_llaves_hash.split(","):
        par = par.strip()
        if ":" in par:
            consumidor, hash_hex = par.split(":", 1)
            resultado[consumidor.strip()] = hash_hex.strip().lower()
    return resultado


def autenticar_consumidor(
    bearer: HTTPAuthorizationCredentials | None = Security(bearer_scheme),
    api_key: str | None = Security(api_key_scheme),
    usuario_origen: str | None = Header(default=None, alias="X-Usuario-Origen"),
) -> IdentidadConsumidor:
    origen = _origen(usuario_origen)
    if settings.auth_modo == "llave":
        if not api_key:
            raise ProblemException(
                status.HTTP_401_UNAUTHORIZED,
                "No autenticado",
                "Se requiere el encabezado X-Api-Key en este ambiente.",
                "https://maestros/errores/no-autenticado",
            )
        hash_recibido = hashlib.sha256(api_key.encode("utf-8")).hexdigest().lower()
        for consumidor, hash_esperado in _parsear_llaves_configuradas().items():
            if hmac.compare_digest(hash_recibido, hash_esperado):
                # En desarrollo/QA con llave temporal se otorgan ambos alcances
                return IdentidadConsumidor(
                    consumidor=consumidor,
                    alcances={"maestros.lectura", "maestros.escritura"},
                    origen=origen,
                )
        raise ProblemException(
            status.HTTP_401_UNAUTHORIZED,
            "Credencial inválida",
            "La llave proporcionada en X-Api-Key no es válida.",
            "https://maestros/errores/credencial-invalida",
        )

    # Modo OAuth2 Entra ID (Producción / QA integrado)
    if not bearer or not bearer.credentials:
        raise ProblemException(
            status.HTTP_401_UNAUTHORIZED,
            "Token requerido",
            "Se requiere un token Bearer OAuth2 válido.",
            "https://maestros/errores/no-autenticado",
        )

    try:
        jwks = _get_jwks_client()
        signing_key = jwks.get_signing_key_from_jwt(bearer.credentials)
        issuer = f"https://login.microsoftonline.com/{settings.entra_tenant_id}/v2.0"
        payload = jwt.decode(
            bearer.credentials,
            signing_key.key,
            algorithms=["RS256"],
            audience=settings.entra_api_audience,
            issuer=issuer,
        )
    except jwt.PyJWTError as exc:
        raise ProblemException(
            status.HTTP_401_UNAUTHORIZED,
            "Token inválido",
            f"No se pudo validar el token OAuth2: {exc}",
            "https://maestros/errores/token-invalido",
        ) from exc

    roles = payload.get("roles", [])
    scp = payload.get("scp", "").split() if isinstance(payload.get("scp"), str) else []
    alcances = set(roles) | set(scp)
    consumidor = payload.get("azp") or payload.get("appid") or payload.get("sub") or "desconocido"

    return IdentidadConsumidor(consumidor=consumidor, alcances=alcances, origen=origen)