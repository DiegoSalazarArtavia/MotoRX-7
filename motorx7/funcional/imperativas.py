"""Las mismas tres operaciones escritas de forma imperativa: ciclos y variables que cambian.

La lista o diccionario que se modifica se crea dentro de la función, así que no se cambia
la entrada. Por eso el resultado es igual al de la versión funcional."""

from __future__ import annotations

from motorx7.dominio import Actividad, Recurso


def recursos_activos(recursos: list[Recurso]) -> list[Recurso]:
    activos = []
    for recurso in recursos:
        if recurso.activo:
            activos.append(recurso)
    return activos


def costo_total(costos: list[float]) -> float:
    total = 0
    for costo in costos:
        total += costo
    return total


def actividades_por_prioridad(actividades: list[Actividad]) -> dict[str, list[str]]:
    grupos: dict[str, list[str]] = {}
    for actividad in actividades:
        clave = actividad.prioridad.value
        if clave not in grupos:
            grupos[clave] = []
        grupos[clave].append(actividad.id)
    return grupos
