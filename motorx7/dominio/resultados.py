"""Resultados: asignaciones, planificaciones, informes y ejecuciones."""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime

from .escenario import Escenario
from .modelos import Intervalo


@dataclass
class Asignacion:
    """Una actividad con sus recursos y su horario."""

    actividad_id: str
    recursos: list[str]
    inicio: datetime
    fin: datetime

    @property
    def intervalo(self) -> Intervalo:
        return Intervalo(self.inicio, self.fin)


@dataclass
class Planificacion:
    asignaciones: list[Asignacion] = field(default_factory=list)
    pendientes: dict[str, str] = field(default_factory=dict)  # actividad -> motivo


@dataclass
class Incidencia:
    """Una violación de una restricción dura."""

    regla: str
    descripcion: str
    actividad_id: str | None = None
    recurso_id: str | None = None
    contexto: dict = field(default_factory=dict)


@dataclass
class Retraso:
    """Minutos de atraso respecto a la fecha límite. Es una penalización, no una violación."""

    actividad_id: str
    minutos: int


@dataclass
class Informe:
    incidencias: list[Incidencia]
    retrasos: list[Retraso]

    @property
    def factible(self) -> bool:
        return len(self.incidencias) == 0

    @property
    def estado(self) -> str:
        return "FACTIBLE" if self.factible else "NO FACTIBLE"

    def violaciones_por_regla(self) -> dict[str, int]:
        conteo: dict[str, int] = {}
        for incidencia in self.incidencias:
            conteo[incidencia.regla] = conteo.get(incidencia.regla, 0) + 1
        return conteo


@dataclass
class Metricas:
    asignadas: int
    pendientes: int
    costo: float
    retraso: int  # minutos
    recursos_usados: int
    utilizacion: float  # de 0 a 1
    violaciones: int
    tiempo: float  # segundos
    aptitud: float
    factible: bool


@dataclass
class Ejecucion:
    """Todo lo de una corrida. Guarda una copia del escenario para que el historial no cambie."""

    algoritmo: str
    fecha: datetime
    semilla: int | None
    parametros: dict
    escenario: Escenario
    plan: Planificacion
    informe: Informe
    metricas: Metricas
    evolucion: list[dict] = field(default_factory=list)  # una fila por generación del genético
    id: str | None = None  # lo pone la base de datos al guardar
