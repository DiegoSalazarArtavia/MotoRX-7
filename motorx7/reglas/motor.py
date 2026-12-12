"""Motor de reglas. Revisa un plan y devuelve un informe. No cambia el plan."""

from __future__ import annotations

from motorx7.dominio import ErrorValidacion, Escenario, Informe, Planificacion, Retraso

from .regla import Regla
from .restricciones import reglas_obligatorias


def calcular_retrasos(escenario: Escenario, plan: Planificacion) -> list[Retraso]:
    retrasos = []
    for s in plan.asignaciones:
        if escenario.existe_actividad(s.actividad_id):
            limite = escenario.actividad(s.actividad_id).fecha_limite
            if s.fin > limite:
                retrasos.append(Retraso(s.actividad_id, int((s.fin - limite).total_seconds() // 60)))
    return retrasos


class MotorReglas:
    """Aplica una lista de reglas. Para agregar una regla nueva no hay que cambiar esta clase."""

    def __init__(self, reglas: list[Regla] | None = None) -> None:
        self._reglas = list(reglas) if reglas is not None else reglas_obligatorias()

    @property
    def reglas(self) -> list[Regla]:
        return list(self._reglas)

    def agregar_regla(self, regla: Regla) -> None:
        if any(r.codigo == regla.codigo for r in self._reglas):
            raise ErrorValidacion("codigo", f"ya existe una regla {regla.codigo}")
        self._reglas.append(regla)

    def validar(self, escenario: Escenario, plan: Planificacion) -> Informe:
        incidencias = []
        for regla in self._reglas:
            incidencias.extend(regla.evaluar(escenario, plan))
        return Informe(incidencias, calcular_retrasos(escenario, plan))
