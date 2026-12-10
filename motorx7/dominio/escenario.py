"""Escenario: raíz del agregado. Única puerta para modificar recursos y actividades."""

from __future__ import annotations

from collections.abc import Iterable, Mapping
from types import MappingProxyType

from .actividades import Actividad, EstadoActividad
from .errores import (
    ErrorCicloDependencias,
    ErrorEscenario,
    ErrorIdDuplicado,
    ErrorOperacion,
    ErrorReferencia,
)
from .grafos import buscar_ciclo
from .recursos import Recurso, validar_texto
from .tiempo import Intervalo


class Escenario:
    """Las colecciones internas son privadas; hacia afuera se exponen vistas de solo lectura."""

    def __init__(self, nombre: str, horizonte: Intervalo, semilla: int | None = None,
                 configuracion: Mapping[str, object] | None = None) -> None:
        self.nombre = validar_texto(nombre, "nombre")
        self.horizonte = horizonte
        self.semilla = semilla
        self.configuracion = dict(configuracion or {})
        self._recursos: dict[str, Recurso] = {}
        self._actividades: dict[str, Actividad] = {}

    @classmethod
    def construir(cls, nombre: str, horizonte: Intervalo, recursos: Iterable[Recurso],
                  actividades: Iterable[Actividad], semilla: int | None = None,
                  configuracion: Mapping[str, object] | None = None) -> Escenario:
        """Carga masiva: acepta cualquier orden y reporta todos los errores juntos."""
        nuevo = cls(nombre, horizonte, semilla, configuracion)
        errores: list[str] = []
        for recurso in recursos:
            if recurso.id in nuevo._recursos:
                errores.append(f"recurso {recurso.id}: ID duplicado")
            nuevo._recursos[recurso.id] = recurso
        for actividad in actividades:
            if actividad.id in nuevo._actividades:
                errores.append(f"actividad {actividad.id}: ID duplicado")
            nuevo._actividades[actividad.id] = actividad
        for actividad in nuevo._actividades.values():
            try:
                nuevo._comprobar_referencias(actividad)
            except ErrorReferencia as error:
                errores.append(f"actividad {actividad.id}: {error}")
        try:
            nuevo._comprobar_ciclos()
        except ErrorCicloDependencias as error:
            errores.append(str(error))
        if errores:
            raise ErrorEscenario(errores)
        return nuevo

    # --- Consulta -----------------------------------------------------------
    @property
    def recursos(self) -> Mapping[str, Recurso]:
        return MappingProxyType(self._recursos)

    @property
    def actividades(self) -> Mapping[str, Actividad]:
        return MappingProxyType(self._actividades)

    def recursos_activos(self) -> list[Recurso]:
        return [r for r in self._recursos.values() if r.activo]

    def actividades_pendientes(self) -> list[Actividad]:
        return [a for a in self._actividades.values() if a.estado is EstadoActividad.PENDIENTE]

    def copia(self) -> Escenario:
        """Copia independiente. Basta copiar los diccionarios: las entidades son inmutables."""
        otra = Escenario(self.nombre, self.horizonte, self.semilla, self.configuracion)
        otra._recursos = dict(self._recursos)
        otra._actividades = dict(self._actividades)
        return otra

    # --- Recursos -----------------------------------------------------------
    def agregar_recurso(self, recurso: Recurso) -> None:
        if recurso.id in self._recursos:
            raise ErrorIdDuplicado(recurso.id)
        self._recursos[recurso.id] = recurso

    def actualizar_recurso(self, recurso: Recurso) -> None:
        self._exigir(self._recursos, recurso.id, "el recurso")
        self._recursos[recurso.id] = recurso

    def desactivar_recurso(self, recurso_id: str) -> None:
        self._exigir(self._recursos, recurso_id, "el recurso")
        self._recursos[recurso_id] = self._recursos[recurso_id].desactivado()

    # --- Actividades --------------------------------------------------------
    def agregar_actividad(self, actividad: Actividad) -> None:
        if actividad.id in self._actividades:
            raise ErrorIdDuplicado(actividad.id)
        self._guardar_actividad(actividad)

    def actualizar_actividad(self, actividad: Actividad) -> None:
        self._exigir(self._actividades, actividad.id, "la actividad")
        self._guardar_actividad(actividad)

    def eliminar_actividad(self, actividad_id: str) -> None:
        self._exigir(self._actividades, actividad_id, "la actividad")
        actividad = self._actividades[actividad_id]
        if actividad.estado is not EstadoActividad.PENDIENTE:
            raise ErrorOperacion(
                f"Solo se eliminan actividades pendientes; {actividad_id} está {actividad.estado}")
        dependientes = sorted(a.id for a in self._actividades.values() if actividad_id in a.dependencias)
        if dependientes:
            raise ErrorOperacion(
                f"No se puede eliminar {actividad_id}: dependen de ella {', '.join(dependientes)}")
        del self._actividades[actividad_id]

    # --- Invariantes --------------------------------------------------------
    def _guardar_actividad(self, actividad: Actividad) -> None:
        self._comprobar_ciclos(actividad)
        self._comprobar_referencias(actividad)
        self._actividades[actividad.id] = actividad  # solo si todo lo anterior pasó

    def _comprobar_referencias(self, actividad: Actividad) -> None:
        faltantes = sorted(actividad.dependencias - self._actividades.keys())
        if faltantes:
            raise ErrorReferencia("dependencias", f"no existen: {', '.join(faltantes)}")

    def _comprobar_ciclos(self, candidata: Actividad | None = None) -> None:
        grafo = {a.id: a.dependencias for a in self._actividades.values()}
        if candidata is not None:
            grafo[candidata.id] = candidata.dependencias
        ciclo = buscar_ciclo(grafo)
        if ciclo:
            raise ErrorCicloDependencias(ciclo)

    @staticmethod
    def _exigir(coleccion: Mapping[str, object], identificador: str, clase: str) -> None:
        if identificador not in coleccion:
            raise ErrorReferencia("id", f"no existe {clase} {identificador}")


def exigir_planificable(escenario: Escenario | None) -> Escenario:
    """Precondición común a todos los algoritmos."""
    if escenario is None:
        raise ErrorOperacion("Debe cargar o generar un escenario")
    if not escenario.recursos_activos():
        raise ErrorOperacion("El escenario no tiene recursos activos")
    if not escenario.actividades_pendientes():
        raise ErrorOperacion("El escenario no tiene actividades pendientes")
    return escenario
