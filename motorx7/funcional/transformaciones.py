"""Transformaciones puras: mismo argumento, mismo resultado, sin modificar la entrada."""

from __future__ import annotations

from collections.abc import Callable, Hashable, Iterable, Mapping
from functools import reduce
from operator import add

from motorx7.dominio import Actividad, Asignacion, Escenario, Intervalo, Prioridad, Recurso, minutos_entre


# --- Funciones de orden superior -----------------------------------------------------------

def componer(*funciones: Callable) -> Callable:
    """componer(f, g)(x) == g(f(x))"""
    return lambda valor: reduce(lambda acumulado, f: f(acumulado), funciones, valor)


def filtrar[T](predicado: Callable[[T], bool]) -> Callable[[Iterable[T]], tuple[T, ...]]:
    return lambda elementos: tuple(filter(predicado, elementos))


def transformar[T, R](funcion: Callable[[T], R]) -> Callable[[Iterable[T]], tuple[R, ...]]:
    return lambda elementos: tuple(map(funcion, elementos))


def ordenar_por[T](clave: Callable[[T], object], descendente: bool = False) -> Callable[[Iterable[T]], tuple[T, ...]]:
    return lambda elementos: tuple(sorted(elementos, key=clave, reverse=descendente))


def agrupar_por[T, K: Hashable](clave: Callable[[T], K]) -> Callable[[Iterable[T]], dict[K, tuple[T, ...]]]:
    """Agrupa conservando el orden de aparición."""
    def agrupar(elementos: Iterable[T]) -> dict[K, tuple[T, ...]]:
        datos = tuple(elementos)
        return {k: tuple(filter(lambda e: clave(e) == k, datos)) for k in dict.fromkeys(map(clave, datos))}
    return agrupar


# --- Tres operaciones comparadas con su versión imperativa (ver imperativas.py) -------------

filtrar_activos: Callable[[Iterable[Recurso]], tuple[Recurso, ...]] = filtrar(lambda r: r.activo)


def sumar_costos(costos: Iterable[float]) -> float:
    return reduce(add, costos, 0)


def agrupar_por_prioridad(actividades: Iterable[Actividad]) -> dict[Prioridad, tuple[str, ...]]:
    grupos = agrupar_por(lambda a: a.prioridad)(actividades)
    return dict(map(lambda p: (p, tuple(map(lambda a: a.id, grupos.get(p, ())))), Prioridad))


# --- Análisis de una planificación ---------------------------------------------------------

def costo_asignacion(recursos: Mapping[str, Recurso]) -> Callable[[Asignacion], float]:
    """Aplicación parcial: fija los recursos y devuelve «asignación -> costo»."""
    return lambda s: sumar_costos(
        recursos[r].costo_de(s.intervalo.minutos) for r in s.recursos if r in recursos)


def costo_total(recursos: Mapping[str, Recurso], asignaciones: Iterable[Asignacion]) -> float:
    return componer(transformar(costo_asignacion(recursos)), sumar_costos)(asignaciones)


def minutos_por_recurso(asignaciones: Iterable[Asignacion]) -> dict[str, int]:
    usos = tuple((r, s.intervalo.minutos) for s in asignaciones for r in s.recursos)
    return reduce(lambda total, uso: {**total, uso[0]: total.get(uso[0], 0) + uso[1]}, usos, {})


def costo_por_recurso(recursos: Mapping[str, Recurso], asignaciones: Iterable[Asignacion]) -> dict[str, float]:
    minutos = minutos_por_recurso(asignaciones)
    return {r: recursos[r].costo_de(minutos[r]) for r in sorted(minutos) if r in recursos}


def tareas_retrasadas(actividades: Mapping[str, Actividad],
                      asignaciones: Iterable[Asignacion]) -> tuple[tuple[str, int], ...]:
    """(actividad, minutos de retraso), de mayor a menor."""
    return componer(
        filtrar(lambda s: s.actividad_id in actividades),
        transformar(lambda s: (s.actividad_id, minutos_entre(actividades[s.actividad_id].fecha_limite, s.fin))),
        filtrar(lambda par: par[1] > 0),
        ordenar_por(lambda par: (-par[1], par[0])))(asignaciones)


def minutos_ofrecidos(recurso: Recurso, horizonte: Intervalo) -> int:
    """Minutos de trabajo que puede absorber en el horizonte, contando su capacidad."""
    return recurso.capacidad * sum(
        i.minutos for d in recurso.disponibilidad if (i := d.interseccion(horizonte)) is not None)


def utilizacion_por_recurso(escenario: Escenario, asignaciones: Iterable[Asignacion]) -> dict[str, float]:
    minutos = minutos_por_recurso(asignaciones)
    ofrecidos = {r.id: minutos_ofrecidos(r, escenario.horizonte) for r in filtrar_activos(escenario.recursos.values())}
    return {r: minutos.get(r, 0) / total for r, total in ofrecidos.items() if total}


def utilizacion_global(escenario: Escenario, asignaciones: Iterable[Asignacion]) -> float:
    activos = filtrar_activos(escenario.recursos.values())
    minutos = minutos_por_recurso(asignaciones)
    ofrecidos = sum(map(lambda r: minutos_ofrecidos(r, escenario.horizonte), activos))
    return sum(map(lambda r: minutos.get(r.id, 0), activos)) / ofrecidos if ofrecidos else 0.0
