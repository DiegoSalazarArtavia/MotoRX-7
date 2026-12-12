"""Genera talleres de prueba al azar (RF-08). Con la misma semilla sale el mismo taller."""

from __future__ import annotations

import random
from datetime import date, datetime, time, timedelta
from enum import Enum

from motorx7.dominio import (
    Actividad,
    Equipo,
    Escenario,
    Intervalo,
    Prioridad,
    Recurso,
    RecursoHumano,
    Requisito,
    TipoRecurso,
    UnidadOperativa,
)

PRIMER_DIA = date(2027, 1, 11)  # un lunes
MANANA = (time(8), time(12))
TARDE = (time(13), time(17))


class Tamano(Enum):
    """(actividades, recursos, días de trabajo)"""

    PEQUENO = (20, 5, 5)
    MEDIANO = (100, 20, 5)
    GRANDE = (500, 50, 10)


# Servicio: (nombre, duración mínima, duración máxima, habilidad del mecánico, equipo que usa o None)
SERVICIOS = [
    ("Cambio de aceite", 45, 60, "aceite", "elevación"),
    ("Revisión de frenos", 90, 150, "frenos", "elevación"),
    ("Diagnóstico eléctrico", 60, 120, "electricidad", "escaneo"),
    ("Reparación de suspensión", 120, 240, "suspensión", "elevación"),
    ("Alineación", 45, 75, "alineación", "alineadora"),
]
HABILIDADES = ["aceite", "frenos", "electricidad", "suspensión", "alineación", "inspección"]
HABILIDAD_QUE_NADIE_TIENE = "vehículos híbridos"


def dias_de_trabajo(cantidad: int) -> list[date]:
    """Los primeros días de lunes a viernes desde PRIMER_DIA."""
    dias = []
    dia = PRIMER_DIA
    while len(dias) < cantidad:
        if dia.weekday() < 5:
            dias.append(dia)
        dia += timedelta(days=1)
    return dias


def turno(dia: date, horas: tuple[time, time]) -> Intervalo:
    return Intervalo(datetime.combine(dia, horas[0]), datetime.combine(dia, horas[1]))


def jornada_completa(dias: list[date]) -> list[Intervalo]:
    return [turno(d, t) for d in dias for t in (MANANA, TARDE)]


def generar_escenario(tamano: Tamano, semilla: int) -> Escenario:
    cantidad_actividades, cantidad_recursos, cantidad_dias = tamano.value
    rng = random.Random(semilla)  # todo el azar sale de aquí
    dias = dias_de_trabajo(cantidad_dias)
    horizonte = Intervalo(datetime.combine(dias[0], MANANA[0]), datetime.combine(dias[-1], TARDE[1]))
    nombre = {"PEQUENO": "Pequeño", "MEDIANO": "Mediano", "GRANDE": "Grande"}[tamano.name]
    escenario = Escenario(f"{nombre} · semilla {semilla}", horizonte, semilla)
    for recurso in _recursos(cantidad_recursos, dias, rng):
        escenario.agregar_recurso(recurso)
    for actividad in _actividades(cantidad_actividades, dias, rng):
        escenario.agregar_actividad(actividad)
    return escenario


def _recursos(cantidad: int, dias: list[date], rng: random.Random) -> list[Recurso]:
    humanos = cantidad * 2 // 5
    bahias = max(1, cantidad // 4)
    equipos = cantidad - humanos - bahias
    recursos: list[Recurso] = []

    for n in range(humanos):
        # Se reparten las habilidades en orden para que todas existan, y se suma una al azar.
        habilidades = {h for i, h in enumerate(HABILIDADES) if i % humanos == n}
        habilidades.add(rng.choice(HABILIDADES))
        horario = jornada_completa(dias)
        if n > 0 and rng.random() < 0.2:  # algunos solo trabajan de mañana
            horario = [turno(d, MANANA) for d in dias]
        recursos.append(RecursoHumano(f"R{len(recursos) + 1:03d}", f"Mecánico {n + 1}", 1,
                                      rng.randrange(4500, 9501, 500), habilidades, horario))

    tipos_equipo = [("Elevador", {"elevación"}), ("Escáner", {"escaneo"}), ("Alineadora", {"alineadora"})]
    if equipos < 3:  # en talleres chicos un equipo hace varias cosas
        tipos_equipo = [("Elevador", {"elevación"}), ("Escáner y alineadora", {"escaneo", "alineadora"})]
    for n in range(equipos):
        nombre, habilidades = tipos_equipo[n % len(tipos_equipo)]
        recursos.append(Equipo(f"R{len(recursos) + 1:03d}", f"{nombre} {n + 1}", 1,
                               rng.randrange(1500, 6001, 500), habilidades, jornada_completa(dias)))

    for n in range(bahias):
        habilidades = {"servicio general", "inspección"} if n % 2 == 0 else {"servicio general"}
        recursos.append(UnidadOperativa(f"R{len(recursos) + 1:03d}", f"Bahía {n + 1}", rng.randint(2, 3),
                                        rng.randrange(1000, 3001, 500), habilidades, jornada_completa(dias)))
    return recursos


def _actividades(cantidad: int, dias: list[date], rng: random.Random) -> list[Actividad]:
    actividades: list[Actividad] = []
    imposibles = set(rng.sample(range(cantidad), max(1, cantidad * 3 // 100)))
    vehiculo = 0
    while len(actividades) < cantidad:
        vehiculo += 1
        llegada = rng.randrange(len(dias))
        inicio = datetime.combine(dias[llegada], MANANA[0])
        entrega = dias[min(len(dias) - 1, llegada + rng.randint(0, 2))]
        limite = datetime.combine(entrega, TARDE[1])
        prioridad = rng.choice(list(Prioridad))
        anterior: str | None = None
        servicios = rng.sample(SERVICIOS, rng.randint(1, 3)) + [("Inspección final", 30, 45, "inspección", None)]
        for nombre, minimo, maximo, habilidad, equipo in servicios:
            if len(actividades) == cantidad:
                break
            if len(actividades) in imposibles:
                habilidad = HABILIDAD_QUE_NADIE_TIENE
            requisitos = [Requisito(TipoRecurso.HUMANO, {habilidad})]
            if equipo:
                requisitos.append(Requisito(TipoRecurso.EQUIPO, {equipo}))
            bahia = "inspección" if habilidad == "inspección" else "servicio general"
            requisitos.append(Requisito(TipoRecurso.UNIDAD, {bahia}))
            id = f"A{len(actividades) + 1:03d}"
            # Solo depende de la actividad anterior del mismo vehículo: así nunca hay ciclos.
            dependencias = {anterior} if anterior and rng.random() < 0.6 else set()
            if nombre == "Inspección final" and anterior:
                dependencias = {anterior}
            actividades.append(Actividad(id, f"{nombre} · vehículo {vehiculo}",
                                         rng.randrange(minimo, maximo + 1, 15), prioridad, inicio, limite,
                                         requisitos, dependencias))
            anterior = id
    return actividades
