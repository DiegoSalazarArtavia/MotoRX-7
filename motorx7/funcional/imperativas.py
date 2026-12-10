"""Versiones imperativas de tres operaciones, para compararlas con las funcionales.

Usan bucles, acumuladores que cambian de valor y listas mutables. Esa mutación es local:
no sale de la función ni altera la entrada, por eso el resultado es equivalente.
"""

from __future__ import annotations

from collections.abc import Iterable

from motorx7.dominio import Actividad, Prioridad, Recurso


def filtrar_activos(recursos: Iterable[Recurso]) -> tuple[Recurso, ...]:
    activos = []
    for recurso in recursos:
        if recurso.activo:
            activos.append(recurso)
    return tuple(activos)


def sumar_costos(costos: Iterable[float]) -> float:
    total = 0
    for costo in costos:
        total += costo
    return total


def agrupar_por_prioridad(actividades: Iterable[Actividad]) -> dict[Prioridad, tuple[str, ...]]:
    grupos: dict[Prioridad, list[str]] = {}
    for prioridad in Prioridad:
        grupos[prioridad] = []
    for actividad in actividades:
        grupos[actividad.prioridad].append(actividad.id)
    resultado = {}
    for prioridad, ids in grupos.items():
        resultado[prioridad] = tuple(ids)
    return resultado
