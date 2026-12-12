"""El escenario: el taller completo con sus recursos y actividades."""

from __future__ import annotations

import copy

from .errores import ErrorOperacion, ErrorValidacion
from .modelos import Actividad, EstadoActividad, Intervalo, Recurso


def buscar_ciclo(dependencias: dict[str, set[str]]) -> list[str] | None:
    """Recorre el grafo de dependencias en profundidad. Si encuentra un ciclo, devuelve la cadena."""
    visitando: list[str] = []  # camino actual
    terminados: set[str] = set()

    def visitar(nodo: str) -> list[str] | None:
        if nodo in terminados:
            return None
        if nodo in visitando:
            return visitando[visitando.index(nodo):] + [nodo]
        visitando.append(nodo)
        for siguiente in sorted(dependencias.get(nodo, set())):
            ciclo = visitar(siguiente)
            if ciclo:
                return ciclo
        visitando.pop()
        terminados.add(nodo)
        return None

    for nodo in sorted(dependencias):
        ciclo = visitar(nodo)
        if ciclo:
            return ciclo
    return None


class Escenario:
    """Guarda los recursos y actividades. Los diccionarios son privados:
    solo se cambian con los métodos de esta clase, que validan antes (encapsulamiento)."""

    def __init__(self, nombre: str, horizonte: Intervalo, semilla: int | None = None) -> None:
        if not nombre.strip():
            raise ErrorValidacion("nombre", "es obligatorio")
        self.nombre = nombre.strip()
        self.horizonte = horizonte
        self.semilla = semilla
        self._recursos: dict[str, Recurso] = {}
        self._actividades: dict[str, Actividad] = {}

    # ----- Consultas -----
    def recursos(self) -> list[Recurso]:
        return sorted(self._recursos.values(), key=lambda r: r.id)

    def actividades(self) -> list[Actividad]:
        return sorted(self._actividades.values(), key=lambda a: a.id)

    def recurso(self, id: str) -> Recurso:
        if id not in self._recursos:
            raise ErrorValidacion("id", f"no existe el recurso {id}")
        return self._recursos[id]

    def actividad(self, id: str) -> Actividad:
        if id not in self._actividades:
            raise ErrorValidacion("id", f"no existe la actividad {id}")
        return self._actividades[id]

    def existe_recurso(self, id: str) -> bool:
        return id in self._recursos

    def existe_actividad(self, id: str) -> bool:
        return id in self._actividades

    def recursos_activos(self) -> list[Recurso]:
        return [r for r in self.recursos() if r.activo]

    def actividades_pendientes(self) -> list[Actividad]:
        return [a for a in self.actividades() if a.estado == EstadoActividad.PENDIENTE]

    def copia(self) -> Escenario:
        """Copia independiente: lo que se cambie después no afecta a la copia."""
        return copy.deepcopy(self)

    # ----- Recursos -----
    def agregar_recurso(self, recurso: Recurso) -> None:
        if recurso.id in self._recursos:
            raise ErrorValidacion("id", f"ID duplicado ({recurso.id})")
        self._recursos[recurso.id] = recurso

    def editar_recurso(self, recurso: Recurso) -> None:
        self.recurso(recurso.id)  # falla si no existe
        self._recursos[recurso.id] = recurso

    def desactivar_recurso(self, id: str) -> None:
        self.recurso(id).activo = False

    # ----- Actividades -----
    def agregar_actividad(self, actividad: Actividad) -> None:
        if actividad.id in self._actividades:
            raise ErrorValidacion("id", f"ID duplicado ({actividad.id})")
        self._revisar_dependencias(actividad)
        self._actividades[actividad.id] = actividad

    def editar_actividad(self, actividad: Actividad) -> None:
        self.actividad(actividad.id)  # falla si no existe
        self._revisar_dependencias(actividad)
        self._actividades[actividad.id] = actividad

    def eliminar_actividad(self, id: str) -> None:
        actividad = self.actividad(id)
        if actividad.estado != EstadoActividad.PENDIENTE:
            raise ErrorOperacion(f"Solo se eliminan actividades pendientes; {id} está {actividad.estado.value}")
        dependientes = sorted(a.id for a in self._actividades.values() if id in a.dependencias)
        if dependientes:
            raise ErrorOperacion(f"No se puede eliminar {id}: dependen de ella {', '.join(dependientes)}")
        del self._actividades[id]

    def _revisar_dependencias(self, actividad: Actividad) -> None:
        """Las dependencias deben existir y no pueden formar un ciclo."""
        faltan = sorted(d for d in actividad.dependencias if d not in self._actividades)
        if faltan:
            raise ErrorValidacion("dependencias", f"no existen: {', '.join(faltan)}")
        grafo = {a.id: a.dependencias for a in self._actividades.values()}
        grafo[actividad.id] = actividad.dependencias
        ciclo = buscar_ciclo(grafo)
        if ciclo:
            raise ErrorValidacion("dependencias", "se forma un ciclo: " + " → ".join(ciclo))
