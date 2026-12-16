from typing import Any, Literal
from pydantic import BaseModel

RecursoSincronizable = Literal[
    "centros",
    "departamentos-centro",
    "canales",
    "grupos",
    "productos",
    "cuentas",
    "conceptos",
]


class CambiosResponse(BaseModel):
    cambios: list[dict[str, Any]]
    siguiente: str
    hay_mas: bool