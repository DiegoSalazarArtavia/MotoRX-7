"""Escenarios simulados y reproducibles del Taller Mecánico Seis Pistones."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date, datetime, time, timedelta
from enum import Enum
from random import Random

from motorx7.dominio import (
    Actividad,
    Equipo,
    ErrorValidacion,
    Escenario,
    Intervalo,
    Prioridad,
    Recurso,
    RecursoHumano,
    Requisito,
    TipoRecurso,
    UnidadOperativa,
)

LUNES_BASE = date(2027, 1, 11)
MANANA = (time(8), time(12))
TARDE = (time(13), time(17))


class Tamano(Enum):
    """(actividades, recursos, días hábiles del horizonte)"""

    PEQUENO = (20, 5, 5)
    MEDIANO = (100, 20, 5)
    GRANDE = (500, 50, 10)

    @property
    def etiqueta(self) -> str:
        nombre = {"PEQUENO": "Pequeño", "MEDIANO": "Mediano", "GRANDE": "Grande"}[self.name]
        return f"{nombre} ({self.value[0]}/{self.value[1]})"


@dataclass(frozen=True, slots=True)
class Servicio:
    nombre: str
    duracion: tuple[int, int]  # minutos, en múltiplos de 15
    habilidad: str
    equipo: str | None
    bahia: str


SERVICIOS = (
    Servicio("Cambio de aceite", (45, 60), "aceite", "elevación", "servicio general"),
    Servicio("Revisión de frenos", (90, 150), "frenos", "elevación", "servicio general"),
    Servicio("Diagnóstico eléctrico", (60, 120), "electricidad", "escaneo", "servicio general"),
    Servicio("Reparación de suspensión", (120, 240), "suspensión", "elevación", "servicio general"),
    Servicio("Alineación", (45, 75), "alineación", "alineación 3D", "servicio general"),
)
INSPECCION = Servicio("Inspección final", (30, 45), "inspección", None, "inspección")
HABILIDADES = tuple(s.habilidad for s in (*SERVICIOS, INSPECCION))
HABILIDAD_AUSENTE = "vehículos híbridos"  # nadie la posee: produce pendientes explicables


def dias_habiles(cantidad: int, desde: date = LUNES_BASE) -> list[date]:
    dias: list[date] = []
    while len(dias) < cantidad:
        if desde.weekday() < 5:
            dias.append(desde)
        desde += timedelta(days=1)
    return dias


def turno(dia: date, horas: tuple[time, time]) -> Intervalo:
    return Intervalo(datetime.combine(dia, horas[0]), datetime.combine(dia, horas[1]))


def jornada(dias: list[date]) -> list[Intervalo]:
    return [turno(d, t) for d in dias for t in (MANANA, TARDE)]


def generar_escenario(tamano: Tamano, semilla: int) -> Escenario:
    return generar(*tamano.value, semilla=semilla, nombre=f"{tamano.etiqueta} · semilla {semilla}")


def generar(actividades: int, recursos: int, dias: int, semilla: int, nombre: str | None = None) -> Escenario:
    """Toda la aleatoriedad sale de Random(semilla): mismos argumentos, mismos datos."""
    if actividades < 1 or dias < 1:
        raise ErrorValidacion("actividades/días", "deben ser mayores o iguales a 1")
    if recursos < 5:
        raise ErrorValidacion("recursos", "se necesitan al menos 5 para cubrir todos los servicios")
    if type(semilla) is not int:
        raise ErrorValidacion("semilla", "debe ser un entero")
    rng = Random(semilla)
    fechas = dias_habiles(dias)
    horizonte = Intervalo(datetime.combine(fechas[0], MANANA[0]), datetime.combine(fechas[-1], TARDE[1]))
    return Escenario.construir(
        nombre or f"{actividades}/{recursos} · semilla {semilla}", horizonte,
        _generar_recursos(recursos, fechas, rng), _generar_actividades(actividades, recursos, fechas, rng),
        semilla, {"actividades": actividades, "recursos": recursos, "dias": dias})


def _generar_recursos(cantidad: int, fechas: list[date], rng: Random) -> list[Recurso]:
    humanos = cantidad * 2 // 5
    unidades = max(1, cantidad // 4)
    equipos = cantidad - humanos - unidades
    resultado: list[Recurso] = []

    def siguiente_id() -> str:
        return f"R{len(resultado) + 1:03d}"

    for n in range(humanos):
        # Reparto circular para que toda habilidad exista, más algunas al azar.
        base = {h for i, h in enumerate(HABILIDADES) if i % humanos == n} or {HABILIDADES[n % len(HABILIDADES)]}
        habilidades = base | set(rng.sample(HABILIDADES, rng.randint(1, 2)))
        resultado.append(RecursoHumano(
            siguiente_id(), f"Mecánico {n + 1}", 1, rng.randrange(4500, 9501, 250), frozenset(habilidades),
            tuple(_disponibilidad_humana(n, fechas, rng))))

    if equipos == 2:
        clases = [("Elevador", {"elevación"}), ("Estación de escaneo y alineación", {"escaneo", "alineación 3D"})]
    else:
        ciclo = [("Elevador", {"elevación"}), ("Escáner", {"escaneo"}), ("Alineadora", {"alineación 3D"}),
                 ("Elevador", {"elevación"})]
        clases = [ciclo[n % len(ciclo)] for n in range(equipos)]
    for n, (clase, habilidades) in enumerate(clases):
        intervalos = jornada(fechas)
        if n and rng.random() < 0.3:  # mantenimiento programado
            intervalos.pop(rng.randrange(len(intervalos)))
        resultado.append(Equipo(siguiente_id(), f"{clase} {n + 1}", 1, rng.randrange(1500, 6001, 250),
                                frozenset(habilidades), tuple(intervalos)))

    for n in range(unidades):
        if unidades == 1:
            clase, habilidades, capacidad = "Bahía mixta", {"servicio general", "inspección"}, 3
        elif n % 3 == 1:
            clase, habilidades, capacidad = "Bahía de inspección", {"inspección"}, rng.randint(1, 2)
        else:
            clase, habilidades, capacidad = "Bahía general", {"servicio general"}, rng.randint(2, 4)
        resultado.append(UnidadOperativa(siguiente_id(), f"{clase} {n + 1}", capacidad,
                                         rng.randrange(1000, 3001, 250), frozenset(habilidades),
                                         tuple(jornada(fechas))))
    return resultado


def _disponibilidad_humana(numero: int, fechas: list[date], rng: Random) -> list[Intervalo]:
    intervalos = jornada(fechas)
    tipo = rng.random() if numero else 1.0  # el primero siempre trabaja la jornada completa
    if tipo < 0.15:
        return [turno(d, MANANA) for d in fechas]
    if tipo < 0.45 and len(intervalos) > 2:  # una ausencia de medio día
        intervalos.pop(rng.randrange(len(intervalos)))
    return intervalos


def _generar_actividades(cantidad: int, recursos: int, fechas: list[date], rng: Random) -> list[Actividad]:
    resultado: list[Actividad] = []
    sin_compatible = set(rng.sample(range(cantidad), max(1, cantidad * 3 // 100)))
    vehiculo = 0
    while len(resultado) < cantidad:
        vehiculo += 1
        servicios = rng.sample(SERVICIOS, rng.randint(1, 3))
        con_inspeccion = rng.random() < 0.6
        llegada = rng.randrange(max(1, len(fechas) * 3 // 5))
        inicio = turno(fechas[llegada], MANANA if rng.random() < 0.7 else TARDE).inicio
        entrega = fechas[min(len(fechas) - 1, llegada + rng.randint(0, 2))]
        limite = datetime.combine(entrega, TARDE[1])
        prioridad = rng.choices(list(Prioridad), weights=(25, 40, 25, 10))[0]
        propias: list[str] = []
        for servicio in (*servicios, *((INSPECCION,) if con_inspeccion else ())):
            if len(resultado) == cantidad:
                break
            # Solo se depende de actividades ya creadas: el grafo no puede tener ciclos.
            if servicio is INSPECCION:
                dependencias = frozenset(propias)
            else:
                dependencias = frozenset(propias[-1:] if rng.random() < 0.6 else ())
            habilidad = HABILIDAD_AUSENTE if len(resultado) in sin_compatible else servicio.habilidad
            ayudantes = 2 if servicio.habilidad == "suspensión" and recursos >= 20 and rng.random() < 0.15 else 1
            requisitos = [Requisito(TipoRecurso.HUMANO, frozenset({habilidad}), ayudantes)]
            if servicio.equipo:
                requisitos.append(Requisito(TipoRecurso.EQUIPO, frozenset({servicio.equipo})))
            requisitos.append(Requisito(TipoRecurso.UNIDAD, frozenset({servicio.bahia})))
            identificador = f"A{len(resultado) + 1:03d}"
            resultado.append(Actividad(
                identificador, f"{servicio.nombre} · vehículo {vehiculo}",
                rng.randrange(servicio.duracion[0], servicio.duracion[1] + 1, 15), prioridad, inicio, limite,
                tuple(requisitos), dependencias))
            propias.append(identificador)
    return resultado


def caso_demostracion() -> Escenario:
    """Caso de la propuesta: elevador compartido, mecánico solo de mañana y cadena con inspección."""
    fechas = dias_habiles(2)
    lunes, martes = fechas
    completo = tuple(jornada(fechas))
    mananas = tuple(turno(d, MANANA) for d in fechas)
    recursos = [
        RecursoHumano("R001", "Mecánico de frenos", 1, 7000, {"frenos", "aceite"}, completo),
        RecursoHumano("R002", "Electricista (solo mañanas)", 1, 9000, {"electricidad"}, mananas),
        RecursoHumano("R003", "Mecánico general", 1, 5000, {"aceite", "inspección"}, completo),
        Equipo("R004", "Elevador", 1, 3000, {"elevación"}, completo),
        Equipo("R005", "Escáner", 1, 2500, {"escaneo"}, completo),
        UnidadOperativa("R006", "Bahía general", 2, 1500, {"servicio general"}, completo),
        UnidadOperativa("R007", "Bahía de inspección", 1, 1000, {"inspección"}, completo),
    ]

    def actividad(numero: int, descripcion: str, duracion: int, prioridad: Prioridad, limite: datetime,
                  habilidad: str, equipo: str | None, bahia: str, *dependencias: str) -> Actividad:
        requisitos = [Requisito(TipoRecurso.HUMANO, {habilidad}), Requisito(TipoRecurso.UNIDAD, {bahia})]
        if equipo:
            requisitos.insert(1, Requisito(TipoRecurso.EQUIPO, {equipo}))
        return Actividad(f"A{numero:03d}", descripcion, duracion, prioridad,
                         datetime.combine(lunes, time(8)), limite, tuple(requisitos), frozenset(dependencias))

    general = "servicio general"
    actividades = [
        actividad(1, "Revisión de frenos · vehículo 1", 180, Prioridad.MEDIA, datetime.combine(lunes, time(17)),
                  "frenos", "elevación", general),
        actividad(2, "Cambio de aceite · vehículo 2", 60, Prioridad.BAJA, datetime.combine(lunes, time(10)),
                  "aceite", "elevación", general),
        actividad(3, "Diagnóstico eléctrico · vehículo 3", 120, Prioridad.BAJA, datetime.combine(lunes, time(12)),
                  "electricidad", "escaneo", general),
        actividad(4, "Reparación eléctrica · vehículo 3", 120, Prioridad.ALTA, datetime.combine(lunes, time(12)),
                  "electricidad", None, general, "A003"),
        actividad(5, "Inspección final · vehículo 3", 30, Prioridad.ALTA, datetime.combine(lunes, time(15)),
                  "inspección", None, "inspección", "A004"),
    ]
    horizonte = Intervalo(datetime.combine(lunes, time(8)), datetime.combine(martes, time(17)))
    return Escenario.construir("Caso de demostración Seis Pistones", horizonte, recursos, actividades, None,
                               {"origen": "propuesta, sección VI"})
