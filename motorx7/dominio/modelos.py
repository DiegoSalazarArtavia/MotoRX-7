"""Clases del taller: intervalos, recursos, requisitos y actividades."""

from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass
from datetime import datetime
from enum import Enum

from .errores import ErrorValidacion


class TipoRecurso(Enum):
    HUMANO = "humano"
    EQUIPO = "equipo"
    UNIDAD = "unidad operativa"


class Prioridad(Enum):
    BAJA = "baja"
    MEDIA = "media"
    ALTA = "alta"
    CRITICA = "crítica"

    @property
    def peso(self) -> int:
        """Valor numérico de la prioridad: baja 1, media 2, alta 3, crítica 4."""
        return list(Prioridad).index(self) + 1


class EstadoActividad(Enum):
    PENDIENTE = "pendiente"
    ASIGNADA = "asignada"
    COMPLETADA = "completada"
    CANCELADA = "cancelada"


@dataclass(frozen=True)
class Intervalo:
    """Tramo de tiempo. Incluye el inicio pero no el fin: 8:00-10:00 no choca con 10:00-11:00."""

    inicio: datetime
    fin: datetime

    def __post_init__(self) -> None:
        if self.inicio >= self.fin:
            raise ErrorValidacion("intervalo", "el inicio debe ser anterior al fin")

    @property
    def minutos(self) -> int:
        return int((self.fin - self.inicio).total_seconds() // 60)

    def contiene(self, otro: Intervalo) -> bool:
        return self.inicio <= otro.inicio and otro.fin <= self.fin

    def se_cruza_con(self, otro: Intervalo) -> bool:
        return self.inicio < otro.fin and otro.inicio < self.fin

    def __str__(self) -> str:
        return f"{self.inicio:%d/%m %H:%M}-{self.fin:%H:%M}"


def _texto(valor: str, campo: str) -> str:
    if not isinstance(valor, str) or not valor.strip():
        raise ErrorValidacion(campo, "es obligatorio")
    return valor.strip()


def _habilidades(valores: set[str]) -> set[str]:
    habilidades = {h.strip().lower() for h in valores if h.strip()}
    if not habilidades:
        raise ErrorValidacion("habilidades", "indique al menos una")
    return habilidades


class Recurso(ABC):
    """Clase abstracta. Cada tipo de recurso es una clase hija."""

    tipo: TipoRecurso

    def __init__(self, id: str, nombre: str, capacidad: int, costo_hora: float,
                 habilidades: set[str], disponibilidad: list[Intervalo], activo: bool = True) -> None:
        if not isinstance(capacidad, int) or isinstance(capacidad, bool) or capacidad < 1:
            raise ErrorValidacion("capacidad", "debe ser un entero mayor o igual a 1")
        if costo_hora < 0:
            raise ErrorValidacion("costo_hora", "no puede ser negativo")
        if not disponibilidad:
            raise ErrorValidacion("disponibilidad", "indique al menos un intervalo")
        ordenada = sorted(disponibilidad, key=lambda i: i.inicio)
        for anterior, siguiente in zip(ordenada, ordenada[1:]):
            if anterior.se_cruza_con(siguiente):
                raise ErrorValidacion("disponibilidad", f"los intervalos {anterior} y {siguiente} se cruzan")
        self.id = _texto(id, "id")
        self.nombre = _texto(nombre, "nombre")
        self.capacidad = capacidad
        self.costo_hora = float(costo_hora)
        self.habilidades = _habilidades(habilidades)
        self.disponibilidad = ordenada
        self.activo = activo

    @abstractmethod
    def describir(self) -> str:
        """Cada tipo de recurso se describe a su manera (polimorfismo)."""

    def esta_disponible(self, intervalo: Intervalo) -> bool:
        """Verdadero si el recurso trabaja durante todo el intervalo."""
        return any(d.contiene(intervalo) for d in self.disponibilidad)

    def costo(self, minutos: int) -> float:
        return self.costo_hora * minutos / 60


class RecursoHumano(Recurso):
    tipo = TipoRecurso.HUMANO

    def describir(self) -> str:
        return f"{self.nombre} puede atender {self.capacidad} trabajo(s) a la vez"


class Equipo(Recurso):
    tipo = TipoRecurso.EQUIPO

    def describir(self) -> str:
        return f"{self.nombre} se puede usar en {self.capacidad} trabajo(s) a la vez"


class UnidadOperativa(Recurso):
    tipo = TipoRecurso.UNIDAD

    def describir(self) -> str:
        return f"{self.nombre} tiene espacio para {self.capacidad} vehículo(s)"


CLASES_RECURSO = {TipoRecurso.HUMANO: RecursoHumano, TipoRecurso.EQUIPO: Equipo,
                  TipoRecurso.UNIDAD: UnidadOperativa}


def crear_recurso(tipo: TipoRecurso, **datos) -> Recurso:
    """Crea un recurso de la clase que corresponde a su tipo."""
    return CLASES_RECURSO[tipo](**datos)


@dataclass
class Requisito:
    """Lo que pide una actividad: cuántos recursos de un tipo y con qué habilidades."""

    tipo: TipoRecurso
    habilidades: set[str]
    cantidad: int = 1

    def __post_init__(self) -> None:
        self.habilidades = _habilidades(self.habilidades)
        if not isinstance(self.cantidad, int) or self.cantidad < 1:
            raise ErrorValidacion("cantidad", "debe ser un entero mayor o igual a 1")

    def acepta(self, recurso: Recurso) -> bool:
        """El recurso sirve si es del tipo pedido y tiene todas las habilidades."""
        return recurso.tipo == self.tipo and self.habilidades <= recurso.habilidades

    def __str__(self) -> str:
        return f"{self.cantidad} {self.tipo.value} ({', '.join(sorted(self.habilidades))})"


class Actividad:
    """Un trabajo del taller."""

    def __init__(self, id: str, descripcion: str, duracion: int, prioridad: Prioridad,
                 inicio_permitido: datetime, fecha_limite: datetime, requisitos: list[Requisito],
                 dependencias: set[str] | None = None,
                 estado: EstadoActividad = EstadoActividad.PENDIENTE) -> None:
        self.id = _texto(id, "id")
        self.descripcion = _texto(descripcion, "descripcion")
        if not isinstance(duracion, int) or duracion <= 0:
            raise ErrorValidacion("duracion", "debe ser mayor que 0")
        if inicio_permitido >= fecha_limite:
            raise ErrorValidacion("fecha_limite", "debe ser posterior al inicio permitido")
        if not requisitos:
            raise ErrorValidacion("requisitos", "se necesita al menos un recurso")
        dependencias = set(dependencias or set())
        if self.id in dependencias:
            raise ErrorValidacion("dependencias", f"{self.id} no puede depender de sí misma")
        self.duracion = duracion
        self.prioridad = prioridad
        self.inicio_permitido = inicio_permitido
        self.fecha_limite = fecha_limite
        self.requisitos = list(requisitos)
        self.dependencias = dependencias
        self.estado = estado

    @property
    def cantidad_recursos(self) -> int:
        return sum(r.cantidad for r in self.requisitos)
