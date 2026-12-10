"""Actividades (servicios del taller) y sus requisitos de recursos."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from enum import StrEnum

from .errores import ErrorValidacion
from .recursos import Recurso, TipoRecurso, normalizar_habilidades, validar_entero, validar_texto
from .tiempo import validar_instante


class Prioridad(StrEnum):
    BAJA = "baja"
    MEDIA = "media"
    ALTA = "alta"
    CRITICA = "crítica"

    @property
    def peso(self) -> int:
        """Importancia relativa usada para ordenar y para la aptitud (1, 2, 4, 8)."""
        return _PESOS[self]


_PESOS = {Prioridad.BAJA: 1, Prioridad.MEDIA: 2, Prioridad.ALTA: 4, Prioridad.CRITICA: 8}


class EstadoActividad(StrEnum):
    PENDIENTE = "pendiente"
    ASIGNADA = "asignada"
    COMPLETADA = "completada"
    CANCELADA = "cancelada"


@dataclass(frozen=True, slots=True)
class Requisito:
    """«cantidad» recursos del tipo indicado que posean todas las habilidades."""

    tipo: TipoRecurso
    habilidades: frozenset[str]
    cantidad: int = 1

    def __post_init__(self) -> None:
        try:
            object.__setattr__(self, "tipo", TipoRecurso(self.tipo))
        except ValueError:
            raise ErrorValidacion("requisitos", f"tipo desconocido ({self.tipo})") from None
        object.__setattr__(self, "habilidades", normalizar_habilidades(self.habilidades))
        validar_entero(self.cantidad, "cantidad de recursos", 1)

    def acepta(self, recurso: Recurso) -> bool:
        return recurso.tipo is self.tipo and self.habilidades <= recurso.habilidades

    def __str__(self) -> str:
        return f"{self.cantidad} × {self.tipo} [{', '.join(sorted(self.habilidades))}]"


@dataclass(frozen=True)
class Actividad:
    id: str
    descripcion: str
    duracion: int  # minutos
    prioridad: Prioridad
    inicio_permitido: datetime
    fecha_limite: datetime
    requisitos: tuple[Requisito, ...]
    dependencias: frozenset[str] = frozenset()
    estado: EstadoActividad = EstadoActividad.PENDIENTE

    def __post_init__(self) -> None:
        object.__setattr__(self, "id", validar_texto(self.id, "id"))
        object.__setattr__(self, "descripcion", validar_texto(self.descripcion, "descripcion"))
        validar_entero(self.duracion, "duracion", 1)
        for campo, enumeracion in (("prioridad", Prioridad), ("estado", EstadoActividad)):
            try:
                object.__setattr__(self, campo, enumeracion(getattr(self, campo)))
            except ValueError:
                raise ErrorValidacion(campo, f"valor no permitido ({getattr(self, campo)})") from None
        validar_instante(self.inicio_permitido, "inicio_permitido")
        validar_instante(self.fecha_limite, "fecha_limite")
        if self.inicio_permitido >= self.fecha_limite:
            raise ErrorValidacion("fecha_limite", "debe ser posterior al inicio permitido")
        object.__setattr__(self, "requisitos", tuple(self.requisitos))
        if not self.requisitos:
            raise ErrorValidacion("requisitos", "se necesita al menos un recurso")
        if isinstance(self.dependencias, str):
            raise ErrorValidacion("dependencias", "debe ser una colección de IDs")
        object.__setattr__(
            self, "dependencias", frozenset(validar_texto(d, "dependencias") for d in self.dependencias))
        if self.id in self.dependencias:
            raise ErrorValidacion("dependencias", f"{self.id} no puede depender de sí misma")

    @property
    def plazas(self) -> tuple[Requisito, ...]:
        """Un requisito por cada recurso individual que hay que asignar."""
        return tuple(r for r in self.requisitos for _ in range(r.cantidad))
