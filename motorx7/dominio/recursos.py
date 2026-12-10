"""Recursos del taller. Son inmutables: editar equivale a crear una copia validada."""

from __future__ import annotations

import math
from abc import ABC, abstractmethod
from collections.abc import Iterable
from dataclasses import dataclass, replace
from datetime import datetime
from enum import StrEnum
from typing import ClassVar

from .errores import ErrorValidacion
from .tiempo import Intervalo, normalizar


class TipoRecurso(StrEnum):
    HUMANO = "humano"
    EQUIPO = "equipo"
    UNIDAD = "unidad operativa"


def validar_texto(valor: object, campo: str) -> str:
    if not isinstance(valor, str) or not valor.strip():
        raise ErrorValidacion(campo, "es obligatorio")
    return valor.strip()


def validar_entero(valor: object, campo: str, minimo: int) -> int:
    # bool es subclase de int: True no debe aceptarse como capacidad 1.
    if type(valor) is not int or valor < minimo:
        raise ErrorValidacion(campo, f"debe ser un entero mayor o igual a {minimo}")
    return valor


def normalizar_habilidades(valores: Iterable[str]) -> frozenset[str]:
    if isinstance(valores, str):
        raise ErrorValidacion("habilidades", "debe ser una colección, no un texto")
    habilidades = frozenset(validar_texto(v, "habilidades").lower() for v in valores)
    if not habilidades:
        raise ErrorValidacion("habilidades", "indique al menos una")
    return habilidades


@dataclass(frozen=True)
class Recurso(ABC):
    """Abstracción común. Cada subclase fija su tipo y cómo describe su ocupación."""

    id: str
    nombre: str
    capacidad: int
    costo_hora: float
    habilidades: frozenset[str]
    disponibilidad: tuple[Intervalo, ...]
    activo: bool = True

    tipo: ClassVar[TipoRecurso]

    def __post_init__(self) -> None:
        # La clase es «frozen»: normalizar un campo exige object.__setattr__.
        object.__setattr__(self, "id", validar_texto(self.id, "id"))
        object.__setattr__(self, "nombre", validar_texto(self.nombre, "nombre"))
        validar_entero(self.capacidad, "capacidad", 1)
        if isinstance(self.costo_hora, bool) or not isinstance(self.costo_hora, (int, float)):
            raise ErrorValidacion("costo_hora", "debe ser un número")
        if not math.isfinite(self.costo_hora) or self.costo_hora < 0:
            raise ErrorValidacion("costo_hora", "debe ser un número finito mayor o igual a 0")
        object.__setattr__(self, "costo_hora", float(self.costo_hora))
        object.__setattr__(self, "habilidades", normalizar_habilidades(self.habilidades))
        object.__setattr__(self, "disponibilidad", normalizar(self.disponibilidad))
        if not self.disponibilidad:
            raise ErrorValidacion("disponibilidad", "indique al menos un intervalo")
        if type(self.activo) is not bool:
            raise ErrorValidacion("activo", "debe ser verdadero o falso")

    @abstractmethod
    def describir_ocupacion(self) -> str:
        """Explica qué significa la capacidad para este tipo de recurso."""

    def cubre(self, inicio: datetime, fin: datetime) -> bool:
        return any(i.contiene(inicio, fin) for i in self.disponibilidad)

    def costo_de(self, minutos: int) -> float:
        return self.costo_hora * minutos / 60

    def desactivado(self) -> Recurso:
        return replace(self, activo=False)


class RecursoHumano(Recurso):
    tipo = TipoRecurso.HUMANO

    def describir_ocupacion(self) -> str:
        return f"{self.nombre} atiende hasta {self.capacidad} trabajo(s) a la vez"


class Equipo(Recurso):
    tipo = TipoRecurso.EQUIPO

    def describir_ocupacion(self) -> str:
        return f"{self.nombre} admite {self.capacidad} uso(s) simultáneo(s)"


class UnidadOperativa(Recurso):
    tipo = TipoRecurso.UNIDAD

    def describir_ocupacion(self) -> str:
        return f"{self.nombre} tiene espacio para {self.capacidad} vehículo(s)"


CLASES_RECURSO: dict[TipoRecurso, type[Recurso]] = {
    clase.tipo: clase for clase in (RecursoHumano, Equipo, UnidadOperativa)
}


def crear_recurso(tipo: TipoRecurso | str, **datos: object) -> Recurso:
    """Fábrica: elige la subclase según el tipo."""
    try:
        clase = CLASES_RECURSO[TipoRecurso(tipo)]
    except ValueError:
        raise ErrorValidacion("tipo", f"tipo de recurso desconocido ({tipo})") from None
    return clase(**datos)  # type: ignore[arg-type]
