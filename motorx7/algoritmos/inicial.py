"""Algoritmo inicial (RF-04): heurística voraz e imperativa.

Ordena las actividades por prioridad, fecha límite e ID, y las acomoda una por una
en la primera hora libre con los recursos más baratos. Nunca vuelve atrás."""

from __future__ import annotations

from motorx7.dominio import Escenario, Planificacion

from .agenda import construir_plan
from .base import Planificador


def orden_por_prioridad(escenario: Escenario) -> list[str]:
    """Mayor prioridad primero; si empatan, la que vence antes; si empatan, por ID."""
    actividades = sorted(escenario.actividades_pendientes(),
                         key=lambda a: (-a.prioridad.peso, a.fecha_limite, a.id))
    return [a.id for a in actividades]


class PlanificadorInicial(Planificador):
    nombre = "Algoritmo inicial"

    def parametros(self) -> dict:
        return {"criterio": "prioridad, fecha límite, ID"}

    def construir_plan(self, escenario: Escenario) -> tuple[Planificacion, list[dict]]:
        return construir_plan(escenario, orden_por_prioridad(escenario)), []
