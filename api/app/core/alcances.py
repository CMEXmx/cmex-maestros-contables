from fastapi import Depends, status
from app.core.errores import ProblemException
from app.core.seguridad import IdentidadConsumidor, autenticar_consumidor


def requerir_alcance(alcance_requerido: str):
    def _verificar(
        identidad: IdentidadConsumidor = Depends(autenticar_consumidor),
    ) -> IdentidadConsumidor:
        if alcance_requerido not in identidad.alcances:
            raise ProblemException(
                status.HTTP_403_FORBIDDEN,
                "Permisos insuficientes",
                f"Se requiere el alcance '{alcance_requerido}' para esta operación.",
                "https://maestros/errores/prohibido",
            )
        return identidad

    return _verificar


requerir_lectura = requerir_alcance("maestros.lectura")
requerir_escritura = requerir_alcance("maestros.escritura")