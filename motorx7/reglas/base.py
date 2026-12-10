"""Piezas del motor: base de hechos, interfaz Regla y regla declarativa."""

from __future__ import annotations

from abc import ABC, abstractmethod
from collections import defaultdict
from collections.abc import Callable, Iterable, Iterator
from dataclasses import dataclass

from motorx7.dominio import Actividad, Asignacion, Escenario, Incidencia, Planificacion, Recurso


class BaseHechos:
    """Hechos conocidos, indexados para que las reglas los consulten como relaciones."""

    def __init__(self, escenario: Escenario, plan: Planificacion) -> None:
        self.recursos = escenario.recursos
        self.actividades = escenario.actividades
        self.asignaciones = plan.asignaciones
        self.por_actividad: dict[str, list[Asignacion]] = defaultdict(list)
        self.por_recurso: dict[str, list[Asignacion]] = defaultdict(list)
        for asignacion in plan.asignaciones:
            self.por_actividad[asignacion.actividad_id].append(asignacion)
            for recurso_id in dict.fromkeys(asignacion.recursos):
                self.por_recurso[recurso_id].append(asignacion)

    def asignadas(self) -> Iterator[tuple[Asignacion, Actividad]]:
        """asignada(S, A), actividad(A)"""
        return ((s, self.actividades[s.actividad_id]) for s in self.asignaciones
                if s.actividad_id in self.actividades)

    def usos(self) -> Iterator[tuple[Asignacion, Recurso]]:
        """usa(S, R), recurso(R)"""
        return ((s, self.recursos[r]) for s in self.asignaciones for r in dict.fromkeys(s.recursos)
                if r in self.recursos)


class Regla(ABC):
    """Una restricción dura. El motor solo conoce esta interfaz (polimorfismo)."""

    codigo: str
    nombre: str
    clausula: str

    @abstractmethod
    def evaluar(self, hechos: BaseHechos) -> Iterable[Incidencia]:
        """Enumera las violaciones sin modificar los hechos."""


@dataclass(frozen=True)
class ReglaDeclarativa(Regla):
    """Regla definida por una consulta que enumera las soluciones de «violacion(...)».

    «clausula» es la lectura lógica equivalente, al estilo de una cláusula de Horn
    con negación como fallo. Es documentación: lo que se ejecuta es «consulta».
    """

    codigo: str
    nombre: str
    clausula: str
    consulta: Callable[[BaseHechos], Iterable[Incidencia]]

    def evaluar(self, hechos: BaseHechos) -> Iterable[Incidencia]:
        return self.consulta(hechos)
