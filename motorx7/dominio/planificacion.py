"""Asignaciones, planificaciones e informes de validación (objetos de valor)."""

from __future__ import annotations

from collections import Counter
from collections.abc import Mapping
from dataclasses import dataclass, field
from datetime import datetime

from .tiempo import Intervalo


@dataclass(frozen=True, slots=True)
class Asignacion:
    actividad_id: str
    recursos: tuple[str, ...]
    intervalo: Intervalo

    @property
    def inicio(self) -> datetime:
        return self.intervalo.inicio

    @property
    def fin(self) -> datetime:
        return self.intervalo.fin


@dataclass(frozen=True)
class Planificacion:
    """Resultado de un algoritmo. Puede ser parcial: «pendientes» explica cada omisión."""

    asignaciones: tuple[Asignacion, ...] = ()
    pendientes: Mapping[str, str] = field(default_factory=dict)  # actividad -> motivo


@dataclass(frozen=True, slots=True)
class Incidencia:
    """Violación de una restricción dura."""

    regla: str
    descripcion: str
    actividad_id: str | None = None
    recurso_id: str | None = None
    contexto: Mapping[str, object] = field(default_factory=dict)


@dataclass(frozen=True, slots=True)
class Retraso:
    """Penalización: no vuelve inválido el plan."""

    actividad_id: str
    minutos: int


@dataclass(frozen=True)
class Informe:
    incidencias: tuple[Incidencia, ...]
    retrasos: tuple[Retraso, ...]

    @property
    def factible(self) -> bool:
        return not self.incidencias

    @property
    def estado(self) -> str:
        return "FACTIBLE" if self.factible else "NO FACTIBLE"

    def violaciones_por_regla(self) -> dict[str, int]:
        return dict(sorted(Counter(i.regla for i in self.incidencias).items()))
