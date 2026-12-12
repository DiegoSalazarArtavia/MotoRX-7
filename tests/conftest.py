"""Datos de prueba que comparten varios archivos de pruebas."""

from datetime import datetime

import pytest

from motorx7.dominio import (
    Actividad,
    Equipo,
    Escenario,
    Intervalo,
    Prioridad,
    RecursoHumano,
    Requisito,
    TipoRecurso,
    UnidadOperativa,
)


def hora(h: int, m: int = 0, dia: int = 11) -> datetime:
    return datetime(2027, 1, dia, h, m)


def mecanico(id: str = "R001", habilidades: set[str] | None = None, desde: int = 8, hasta: int = 12,
             capacidad: int = 1, costo: float = 5000) -> RecursoHumano:
    return RecursoHumano(id, f"Mecánico {id}", capacidad, costo, habilidades or {"frenos"},
                         [Intervalo(hora(desde), hora(hasta))])


def trabajo(id: str, minutos: int = 60, prioridad: Prioridad = Prioridad.MEDIA, habilidad: str = "frenos",
            dependencias: set[str] | None = None, limite: datetime | None = None) -> Actividad:
    return Actividad(id, f"Trabajo {id}", minutos, prioridad, hora(8), limite or hora(17),
                     [Requisito(TipoRecurso.HUMANO, {habilidad})], dependencias or set())


@pytest.fixture
def escenario_simple() -> Escenario:
    """Un mecánico de 8 a 12 y dos trabajos de frenos de 1 hora."""
    e = Escenario("Prueba", Intervalo(hora(8), hora(17)))
    e.agregar_recurso(mecanico())
    e.agregar_actividad(trabajo("A001"))
    e.agregar_actividad(trabajo("A002"))
    return e


@pytest.fixture
def escenario_taller() -> Escenario:
    """Caso de demostración: dos vehículos compiten por el único elevador."""
    dia = [Intervalo(hora(8), hora(12)), Intervalo(hora(13), hora(17))]
    e = Escenario("Taller", Intervalo(hora(8), hora(17)))
    e.agregar_recurso(RecursoHumano("R001", "Mecánico de frenos", 1, 7000, {"frenos", "aceite"}, dia))
    e.agregar_recurso(RecursoHumano("R002", "Mecánico general", 1, 5000, {"aceite"}, dia))
    e.agregar_recurso(Equipo("R003", "Elevador", 1, 3000, {"elevación"}, dia))
    e.agregar_recurso(UnidadOperativa("R004", "Bahía", 2, 1500, {"servicio general"}, dia))

    def servicio(id, minutos, prioridad, habilidad, limite):
        return Actividad(id, f"Servicio {id}", minutos, prioridad, hora(8), limite,
                         [Requisito(TipoRecurso.HUMANO, {habilidad}), Requisito(TipoRecurso.EQUIPO, {"elevación"}),
                          Requisito(TipoRecurso.UNIDAD, {"servicio general"})])

    e.agregar_actividad(servicio("A001", 180, Prioridad.MEDIA, "frenos", hora(17)))
    e.agregar_actividad(servicio("A002", 60, Prioridad.BAJA, "aceite", hora(10)))
    return e
