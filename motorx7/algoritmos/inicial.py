"""Algoritmo inicial: heurística voraz, imperativa y determinista."""

from __future__ import annotations

from collections.abc import Mapping
from enum import StrEnum

from motorx7.dominio import Escenario, Planificacion
from motorx7.dominio.ejecucion import Generacion
from motorx7.reglas import MotorReglas

from .agenda import SIN_HORARIO, Agenda, Problema
from .aptitud import Pesos
from .base import Planificador, Progreso


class Criterio(StrEnum):
    PRIORIDAD = "prioridad, fecha límite, ID"
    PRIORIDAD_ID = "prioridad, ID"
    FECHA = "fecha límite, prioridad, ID"


def ordenar_actividades(escenario: Escenario, problema: Problema, criterio: Criterio) -> list[int]:
    """Orden total: el ID deshace cualquier empate, por lo que siempre es el mismo."""
    def clave(indice: int) -> tuple:
        a = escenario.actividades[problema.ids[indice]]
        if criterio is Criterio.PRIORIDAD:
            return (-a.prioridad.peso, a.fecha_limite, a.id)
        if criterio is Criterio.PRIORIDAD_ID:
            return (-a.prioridad.peso, a.id)
        return (a.fecha_limite, -a.prioridad.peso, a.id)
    return problema.orden_ejecutable(sorted(range(len(problema)), key=clave))


class PlanificadorInicial(Planificador):
    nombre = "Algoritmo inicial"

    def __init__(self, criterio: Criterio = Criterio.PRIORIDAD, pesos: Pesos = Pesos(),
                 motor: MotorReglas | None = None) -> None:
        super().__init__(pesos, motor)
        self.criterio = Criterio(criterio)

    def parametros(self) -> Mapping[str, object]:
        return {"criterio": str(self.criterio)}

    def _planificar(self, escenario: Escenario,
                    progreso: Progreso | None) -> tuple[Planificacion, tuple[Generacion, ...]]:
        problema = Problema(escenario)
        agenda = Agenda(problema)
        for actividad in ordenar_actividades(escenario, problema, self.criterio):
            motivo = agenda.motivo_bloqueo(actividad)
            if motivo is not None:
                agenda.descartar(actividad, motivo)
                continue
            # Los candidatos vienen ordenados por costo: se toma el más barato que esté libre.
            hueco = agenda.buscar(actividad, problema.candidatos[actividad])
            if hueco is None:
                agenda.descartar(actividad, SIN_HORARIO)
                continue
            inicio, recursos = hueco
            agenda.reservar(actividad, inicio, recursos)
        return agenda.a_planificacion(), ()
