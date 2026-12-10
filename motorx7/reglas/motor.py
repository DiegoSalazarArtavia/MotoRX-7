"""Motor de reglas: aplica cualquier conjunto de reglas e informa, sin tocar el plan."""

from __future__ import annotations

from collections.abc import Iterable

from motorx7.dominio import ErrorValidacion, Escenario, Informe, Planificacion, Retraso, minutos_entre

from .base import BaseHechos, Regla
from .restricciones import reglas_obligatorias


def calcular_retrasos(escenario: Escenario, plan: Planificacion) -> tuple[Retraso, ...]:
    return tuple(
        Retraso(s.actividad_id, minutos_entre(a.fecha_limite, s.fin))
        for s in plan.asignaciones
        if (a := escenario.actividades.get(s.actividad_id)) is not None and s.fin > a.fecha_limite)


class MotorReglas:
    def __init__(self, reglas: Iterable[Regla] | None = None) -> None:
        self._reglas = tuple(reglas) if reglas is not None else reglas_obligatorias()
        codigos = [r.codigo for r in self._reglas]
        if len(set(codigos)) != len(codigos):
            raise ErrorValidacion("reglas", "hay códigos de regla repetidos")

    @property
    def reglas(self) -> tuple[Regla, ...]:
        return self._reglas

    def con_regla(self, nueva: Regla) -> MotorReglas:
        """Extensión sin reescritura: devuelve otro motor y deja intacto el actual."""
        return MotorReglas((*self._reglas, nueva))

    def validar(self, escenario: Escenario, plan: Planificacion) -> Informe:
        hechos = BaseHechos(escenario, plan)
        incidencias = tuple(i for r in self._reglas for i in r.evaluar(hechos))
        return Informe(incidencias, calcular_retrasos(escenario, plan))
