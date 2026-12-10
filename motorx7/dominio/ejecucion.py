"""Registro completo de una corrida: datos de entrada, parámetros, plan y resultados."""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass, field
from datetime import datetime

from .escenario import Escenario
from .planificacion import Informe, Planificacion


@dataclass(frozen=True)
class Metricas:
    total: int
    asignadas: int
    pendientes: int
    costo: float
    retraso_min: int
    retrasadas: int
    recursos_usados: int
    utilizacion: float  # 0..1
    violaciones: Mapping[str, int]
    aptitud: float
    factible: bool
    tiempo_s: float


@dataclass(frozen=True, slots=True)
class Generacion:
    numero: int
    mejor: float
    promedio: float
    peor: float
    factibles: int


@dataclass(frozen=True)
class Ejecucion:
    """«escenario» es una copia tomada al ejecutar: cambios posteriores no alteran el historial."""

    algoritmo: str
    parametros: Mapping[str, object]
    semilla: int | None
    escenario: Escenario
    plan: Planificacion
    informe: Informe
    metricas: Metricas
    fecha: datetime
    evolucion: tuple[Generacion, ...] = ()
    id: str | None = None  # lo asigna el repositorio al guardar
    notas: Mapping[str, object] = field(default_factory=dict)
