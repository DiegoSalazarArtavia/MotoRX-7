"""Funciones puras: con la misma entrada dan el mismo resultado y no modifican los datos que reciben."""

from __future__ import annotations

from collections.abc import Callable
from functools import reduce

from motorx7.dominio import Actividad, Asignacion, Escenario, Planificacion, Recurso


# ----- Funciones de orden superior (reciben o devuelven funciones) -----

def componer(*funciones: Callable) -> Callable:
    """componer(f, g)(x) es lo mismo que g(f(x))."""
    return lambda valor: reduce(lambda resultado, f: f(resultado), funciones, valor)


def filtrar(condicion: Callable) -> Callable:
    return lambda datos: list(filter(condicion, datos))


def transformar(funcion: Callable) -> Callable:
    return lambda datos: list(map(funcion, datos))


def ordenar_por(clave: Callable, de_mayor_a_menor: bool = False) -> Callable:
    return lambda datos: sorted(datos, key=clave, reverse=de_mayor_a_menor)


# ----- Las tres operaciones que se comparan con la versión imperativa -----

def recursos_activos(recursos: list[Recurso]) -> list[Recurso]:
    return filtrar(lambda r: r.activo)(recursos)


def costo_total(costos: list[float]) -> float:
    return reduce(lambda total, costo: total + costo, costos, 0)


def actividades_por_prioridad(actividades: list[Actividad]) -> dict[str, list[str]]:
    """Crea un diccionario nuevo en cada paso en vez de modificar uno existente."""
    return reduce(lambda grupos, a: {**grupos, a.prioridad.value: grupos.get(a.prioridad.value, []) + [a.id]},
                  actividades, {})


# ----- Métricas de una planificación -----

def costo_de_asignacion(escenario: Escenario) -> Callable[[Asignacion], float]:
    """Devuelve una función que calcula el costo de una asignación en este escenario."""
    return lambda s: sum(escenario.recurso(r).costo(s.intervalo.minutos) for r in s.recursos)


def costo_del_plan(escenario: Escenario, plan: Planificacion) -> float:
    return componer(transformar(costo_de_asignacion(escenario)), costo_total)(plan.asignaciones)


def costo_por_recurso(escenario: Escenario, plan: Planificacion) -> dict[str, float]:
    usos = [(r, escenario.recurso(r).costo(s.intervalo.minutos)) for s in plan.asignaciones for r in s.recursos]
    return reduce(lambda total, uso: {**total, uso[0]: total.get(uso[0], 0) + uso[1]}, usos, {})


def tareas_retrasadas(escenario: Escenario, plan: Planificacion) -> list[tuple[str, int]]:
    """(actividad, minutos de retraso), de mayor a menor retraso."""
    def retraso(s: Asignacion) -> tuple[str, int]:
        limite = escenario.actividad(s.actividad_id).fecha_limite
        return s.actividad_id, int((s.fin - limite).total_seconds() // 60)

    return componer(
        transformar(retraso),
        filtrar(lambda par: par[1] > 0),
        ordenar_por(lambda par: par[1], de_mayor_a_menor=True),
    )(plan.asignaciones)


def utilizacion(escenario: Escenario, plan: Planificacion) -> float:
    """Minutos usados entre minutos que los recursos activos ofrecen (de 0 a 1)."""
    activos = recursos_activos(escenario.recursos())
    ofrecidos = sum(map(lambda r: r.capacidad * sum(d.minutos for d in r.disponibilidad), activos))
    ids_activos = {r.id for r in activos}
    usados = sum(s.intervalo.minutos for s in plan.asignaciones for r in s.recursos if r in ids_activos)
    return usados / ofrecidos if ofrecidos else 0.0
