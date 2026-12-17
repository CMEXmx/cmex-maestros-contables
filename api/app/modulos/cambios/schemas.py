from typing import Any, Literal
from pydantic import BaseModel

RecursoSincronizable = Literal[
    "centros",
    "departamentos-centro",
    "companias",
    "canales",
    "grupos",
    "productos",
    "proyectos",
    "cuentas",
    "conceptos",
]


class CambiosResponse(BaseModel):
    cambios: list[dict[str, Any]]
    siguiente: str
    hay_mas: bool