"""Constructores breves para que cada prueba muestre solo lo que le importa."""

from __future__ import annotations

from datetime import datetime

import pytest

from motorx7.dominio import (
    Actividad,
    Asignacion,
    Escenario,
    Intervalo,
    Planificacion,
    Prioridad,
    Requisito,
    TipoRecurso,
    crear_recurso,
)


def hora(h: int, m: int = 0, dia: int = 11) -> datetime:
    return datetime(2027, 1, dia, h, m)


def tramo(desde: int, hasta: int, dia: int = 11) -> Intervalo:
    return Intervalo(hora(desde, dia=dia), hora(hasta, dia=dia))


def recurso(id="R001", tipo="humano", capacidad=1, costo=1000, habilidades=("frenos",), disponibilidad=None,
            activo=True):
    return crear_recurso(tipo, id=id, nombre=f"Recurso {id}", capacidad=capacidad, costo_hora=costo,
                         habilidades=habilidades, disponibilidad=disponibilidad or [tramo(8, 17)], activo=activo)


def actividad(id="A001", duracion=60, prioridad=Prioridad.MEDIA, inicio=None, limite=None, requisitos=None,
              dependencias=(), estado="pendiente"):
    return Actividad(id, f"Actividad {id}", duracion, prioridad, inicio or hora(8), limite or hora(17),
                     requisitos or (Requisito(TipoRecurso.HUMANO, {"frenos"}),), frozenset(dependencias), estado)


def escenario(recursos, actividades, horizonte=None):
    return Escenario.construir("Prueba", horizonte or tramo(8, 17), recursos, actividades)


def plan(*asignaciones):
    """plan(("A001", "R001", 8, 12), ...)"""
    return Planificacion(tuple(
        Asignacion(a, (r,) if isinstance(r, str) else tuple(r), tramo(desde, hasta))
        for a, r, desde, hasta in asignaciones))


@pytest.fixture
def repo(tmp_path):
    from motorx7.persistencia import Repositorio
    return Repositorio(tmp_path / "prueba.db")
