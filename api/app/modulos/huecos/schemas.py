from pydantic import BaseModel


class DepartamentoSinCentroItem(BaseModel):
    departamento_id: int
    s21: str | None = None


class CentroIncompletoItem(BaseModel):
    centro_id: int
    nombre: str


class ConceptoSinReglaItem(BaseModel):
    sistema: str
    concepto: str


class HuecosResponse(BaseModel):
    departamentos_sin_centro: list[DepartamentoSinCentroItem]
    centros_sin_arcs: list[CentroIncompletoItem]
    centros_sin_atributos: list[CentroIncompletoItem]
    conceptos_sin_regla: list[ConceptoSinReglaItem]

    @property
    def total_huecos(self) -> int:
        return (
            len(self.departamentos_sin_centro)
            + len(self.centros_sin_arcs)
            + len(self.centros_sin_atributos)
            + len(self.conceptos_sin_regla)
        )