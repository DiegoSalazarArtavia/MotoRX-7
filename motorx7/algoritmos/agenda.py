"""Construye un plan acomodando las actividades una por una, en el orden que se le dé.

La usan los dos algoritmos: el inicial le da un orden por prioridad y el genético
le da el orden de cada cromosoma."""

from __future__ import annotations

from datetime import datetime, timedelta

from motorx7.dominio import (
    Actividad,
    Asignacion,
    EstadoActividad,
    Escenario,
    Intervalo,
    Planificacion,
    Recurso,
)

SIN_HORARIO = "No hay un horario libre con los recursos necesarios dentro del horizonte"


class Agenda:
    """Lleva las reservas de cada recurso mientras se arma el plan."""

    def __init__(self, escenario: Escenario) -> None:
        self.escenario = escenario
        self.activos = sorted(escenario.recursos_activos(), key=lambda r: (r.costo_hora, r.id))
        self.reservas: dict[str, list[Intervalo]] = {r.id: [] for r in self.activos}
        self.asignaciones: list[Asignacion] = []
        self.pendientes: dict[str, str] = {}
        self.fin_de: dict[str, datetime] = {}  # cuándo termina cada actividad ya acomodada

    def esta_libre(self, recurso: Recurso, intervalo: Intervalo) -> bool:
        """El recurso trabaja en ese horario y todavía no llenó su capacidad."""
        if not recurso.esta_disponible(intervalo):
            return False
        ocupados = sum(1 for r in self.reservas[recurso.id] if r.se_cruza_con(intervalo))
        return ocupados < recurso.capacidad

    def elegir_recursos(self, actividad: Actividad, intervalo: Intervalo) -> list[str] | None:
        """Para cada requisito toma los recursos libres más baratos. None si falta alguno."""
        elegidos: list[str] = []
        for requisito in actividad.requisitos:
            libres = [r.id for r in self.activos
                      if requisito.acepta(r) and r.id not in elegidos and self.esta_libre(r, intervalo)]
            if len(libres) < requisito.cantidad:
                return None
            elegidos += libres[:requisito.cantidad]
        return elegidos

    def motivo_de_bloqueo(self, actividad: Actividad) -> str | None:
        """Razones por las que la actividad no se puede acomodar a ninguna hora."""
        for d in sorted(actividad.dependencias):
            completada = self.escenario.actividad(d).estado == EstadoActividad.COMPLETADA
            if not completada and d not in self.fin_de:
                return f"Su dependencia {d} quedó sin asignar"
        for requisito in actividad.requisitos:
            compatibles = [r for r in self.activos if requisito.acepta(r)]
            if len(compatibles) < requisito.cantidad:
                return f"No hay suficientes recursos activos para: {requisito}"
        return None

    def horas_posibles(self, actividad: Actividad) -> list[datetime]:
        """Horas en las que vale la pena probar: el inicio mínimo, cuando empieza el turno
        de un recurso o cuando termina una reserva."""
        minimo = max([actividad.inicio_permitido, self.escenario.horizonte.inicio]
                     + [self.fin_de[d] for d in actividad.dependencias if d in self.fin_de])
        horas = {minimo}
        for r in self.activos:
            if any(q.acepta(r) for q in actividad.requisitos):
                horas.update(d.inicio for d in r.disponibilidad)
                horas.update(reserva.fin for reserva in self.reservas[r.id])
        return sorted(h for h in horas if h >= minimo)

    def acomodar(self, actividad: Actividad) -> None:
        """Busca la primera hora en que hay recursos y la reserva; si no hay, la deja pendiente."""
        motivo = self.motivo_de_bloqueo(actividad)
        if motivo:
            self.pendientes[actividad.id] = motivo
            return
        for hora in self.horas_posibles(actividad):
            intervalo = Intervalo(hora, hora + timedelta(minutes=actividad.duracion))
            if intervalo.fin > self.escenario.horizonte.fin:
                break
            recursos = self.elegir_recursos(actividad, intervalo)
            if recursos:
                for r in recursos:
                    self.reservas[r].append(intervalo)
                self.asignaciones.append(Asignacion(actividad.id, recursos, intervalo.inicio, intervalo.fin))
                self.fin_de[actividad.id] = intervalo.fin
                return
        self.pendientes[actividad.id] = SIN_HORARIO


def respetar_dependencias(orden: list[str], escenario: Escenario) -> list[str]:
    """Reacomoda el orden para que cada actividad quede después de sus dependencias."""
    pendientes = list(orden)
    resultado: list[str] = []
    while pendientes:
        for id in pendientes:
            dependencias = escenario.actividad(id).dependencias
            if all(d in resultado or d not in orden for d in dependencias):
                resultado.append(id)
                pendientes.remove(id)
                break
    return resultado


def construir_plan(escenario: Escenario, orden: list[str]) -> Planificacion:
    """Acomoda las actividades en el orden dado y devuelve el plan."""
    agenda = Agenda(escenario)
    for id in respetar_dependencias(orden, escenario):
        agenda.acomodar(escenario.actividad(id))
    agenda.asignaciones.sort(key=lambda s: (s.inicio, s.actividad_id))
    return Planificacion(agenda.asignaciones, agenda.pendientes)
