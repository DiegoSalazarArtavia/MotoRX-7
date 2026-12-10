"""Representación numérica del problema y búsqueda del primer horario factible.

Los algoritmos consultan miles de veces la disponibilidad. Para que sea rápido, las
fechas se traducen a minutos desde el inicio del horizonte y los IDs a índices.
"""

from __future__ import annotations

import heapq
from collections.abc import Sequence
from datetime import timedelta

from motorx7.dominio import (
    Asignacion,
    Escenario,
    EstadoActividad,
    Intervalo,
    Planificacion,
    emparejar,
    minutos_entre,
)

Tramo = tuple[int, int, int]  # inicio, fin, cupos libres
Reserva = tuple[int, int, tuple[int, ...]]  # actividad, inicio, recursos


class Problema:
    """Vista inmutable (por convención) del escenario: recursos activos y actividades pendientes."""

    def __init__(self, escenario: Escenario) -> None:
        self.base = escenario.horizonte.inicio
        recursos = sorted(escenario.recursos_activos(), key=lambda r: r.id)
        actividades = sorted(escenario.actividades_pendientes(), key=lambda a: a.id)
        self.recursos = [r.id for r in recursos]
        self.costos = [r.costo_hora for r in recursos]
        self.ids = [a.id for a in actividades]
        indice = {a: i for i, a in enumerate(self.ids)}

        self.tramos: list[list[Tramo]] = [
            [(self._minuto(i.inicio), self._minuto(i.fin), r.capacidad)
             for d in r.disponibilidad if (i := d.interseccion(escenario.horizonte))]
            for r in recursos]
        self.duracion = [a.duracion for a in actividades]
        self.minimo = [max(0, self._minuto(a.inicio_permitido)) for a in actividades]
        self.previas: list[list[int]] = []
        self.motivo_fijo: list[str | None] = []
        # candidatos[a][p]: recursos aptos para la plaza p, del más barato al más caro.
        self.candidatos: list[list[tuple[int, ...]]] = []
        for a in actividades:
            self.candidatos.append([
                tuple(sorted((n for n, r in enumerate(recursos) if q.acepta(r)),
                             key=lambda n: (self.costos[n], n)))
                for q in a.plazas])
            self.previas.append([indice[d] for d in sorted(a.dependencias) if d in indice])
            self.motivo_fijo.append(self._motivo_fijo(escenario, a.id, len(self.candidatos) - 1))
        self.siguientes: list[list[int]] = [[] for _ in actividades]
        for a, previas in enumerate(self.previas):
            for previa in previas:
                self.siguientes[previa].append(a)

    def __len__(self) -> int:
        return len(self.ids)

    def _minuto(self, instante) -> int:
        return minutos_entre(self.base, instante)

    def _motivo_fijo(self, escenario: Escenario, actividad_id: str, a: int) -> str | None:
        """Causas que ningún orden ni horario puede resolver."""
        actividad = escenario.actividades[actividad_id]
        for d in sorted(actividad.dependencias):
            estado = escenario.actividades[d].estado
            if estado not in (EstadoActividad.PENDIENTE, EstadoActividad.COMPLETADA):
                return f"Su dependencia {d} está {estado}, no completada"
        for plaza, opciones in zip(actividad.plazas, self.candidatos[a]):
            if not opciones:
                return f"No hay recurso activo de tipo {plaza.tipo} con: {', '.join(sorted(plaza.habilidades))}"
        if emparejar(self.candidatos[a]) is None:
            return "No hay suficientes recursos activos distintos para cubrir todos los requisitos"
        return None

    def orden_ejecutable(self, orden: Sequence[int]) -> list[int]:
        """Reordena lo mínimo para que cada actividad aparezca después de sus dependencias."""
        posicion = [0] * len(self)
        for p, a in enumerate(orden):
            posicion[a] = p
        faltan = [len(p) for p in self.previas]
        listas = [(posicion[a], a) for a in range(len(self)) if not faltan[a]]
        heapq.heapify(listas)
        resultado: list[int] = []
        while listas:
            _, a = heapq.heappop(listas)
            resultado.append(a)
            for s in self.siguientes[a]:
                faltan[s] -= 1
                if not faltan[s]:
                    heapq.heappush(listas, (posicion[s], s))
        return resultado


class Agenda:
    """Estado mutable de una construcción: cupos libres, reservas hechas y pendientes."""

    def __init__(self, problema: Problema) -> None:
        self.problema = problema
        self._libres = [list(t) for t in problema.tramos]  # copia: el problema no se altera
        self._fin: dict[int, int] = {}
        self.reservas: list[Reserva] = []
        self.pendientes: dict[int, str] = {}

    def motivo_bloqueo(self, a: int) -> str | None:
        """Razón conocida de antemano por la que «a» no puede programarse."""
        if self.problema.motivo_fijo[a]:
            return self.problema.motivo_fijo[a]
        for previa in self.problema.previas[a]:
            if previa not in self._fin:
                return f"Su dependencia {self.problema.ids[previa]} quedó sin asignar"
        return None

    def inicio_minimo(self, a: int) -> int:
        return max([self.problema.minimo[a], *(self._fin[p] for p in self.problema.previas[a])])

    def buscar(self, a: int, plazas: Sequence[Sequence[int]]) -> tuple[int, tuple[int, ...]] | None:
        """Primer instante en que un recurso distinto de cada plaza está libre toda la duración."""
        duracion = self.problema.duracion[a]
        recursos = {r for plaza in plazas for r in plaza}
        instante = self.inicio_minimo(a)
        while True:
            proximo: dict[int, int] = {}
            for r in recursos:
                inicio = self._proximo_hueco(r, instante, duracion)
                if inicio is not None:
                    proximo[r] = inicio
            # Cota inferior: todas las plazas necesitan al menos un candidato libre.
            cota = instante
            for plaza in plazas:
                inicios = [proximo[r] for r in plaza if r in proximo]
                if not inicios:
                    return None
                cota = max(cota, min(inicios))
            if cota > instante:
                instante = cota
                continue
            eleccion = emparejar([[r for r in plaza if proximo.get(r) == instante] for plaza in plazas])
            if eleccion is not None:
                return instante, tuple(eleccion)
            # Dos plazas compiten por los mismos recursos: esperar a que se sume otro.
            posteriores = [t for t in proximo.values() if t > instante]
            if not posteriores:
                return None
            instante = min(posteriores)

    def reservar(self, a: int, inicio: int, recursos: tuple[int, ...]) -> None:
        fin = inicio + self.problema.duracion[a]
        for r in recursos:
            self._ocupar(r, inicio, fin)
        self._fin[a] = fin
        self.reservas.append((a, inicio, recursos))

    def descartar(self, a: int, motivo: str) -> None:
        self.pendientes[a] = motivo

    def a_planificacion(self) -> Planificacion:
        p = self.problema
        return Planificacion(
            tuple(Asignacion(p.ids[a], tuple(p.recursos[r] for r in recursos),
                             Intervalo(p.base + timedelta(minutes=inicio),
                                       p.base + timedelta(minutes=inicio + p.duracion[a])))
                  for a, inicio, recursos in sorted(self.reservas, key=lambda x: (x[1], x[0]))),
            {p.ids[a]: motivo for a, motivo in sorted(self.pendientes.items())})

    def _proximo_hueco(self, r: int, desde: int, duracion: int) -> int | None:
        comienzo = fin_previo = -1
        for inicio, fin, _ in self._libres[r]:
            if fin <= desde:
                continue
            if inicio != fin_previo:  # hay un corte: empieza otro hueco
                comienzo = inicio if inicio > desde else desde
            if fin - comienzo >= duracion:
                return comienzo
            fin_previo = fin
        return None

    def _ocupar(self, r: int, desde: int, hasta: int) -> None:
        """Resta un cupo en [desde, hasta); los tramos sin cupos desaparecen."""
        nuevos: list[Tramo] = []
        for inicio, fin, cupos in self._libres[r]:
            if fin <= desde or inicio >= hasta:
                nuevos.append((inicio, fin, cupos))
                continue
            if inicio < desde:
                nuevos.append((inicio, desde, cupos))
            if cupos > 1:
                nuevos.append((max(inicio, desde), min(fin, hasta), cupos - 1))
            if fin > hasta:
                nuevos.append((hasta, fin, cupos))
        self._libres[r] = nuevos


SIN_HORARIO = "No hay un horario común libre de los recursos compatibles dentro del horizonte"
