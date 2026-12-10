"""Planificador: abstracción común (método plantilla) a todos los algoritmos."""

from __future__ import annotations

from abc import ABC, abstractmethod
from collections.abc import Callable, Mapping
from dataclasses import asdict
from datetime import datetime
from time import perf_counter

from motorx7.dominio import Escenario, Planificacion, exigir_planificable
from motorx7.dominio.ejecucion import Ejecucion, Generacion
from motorx7.funcional.metricas import calcular_metricas
from motorx7.reglas import MotorReglas

from .aptitud import FuncionAptitud, Pesos

Progreso = Callable[[int, int, float], None]  # paso, total, mejor aptitud


class Planificador(ABC):
    nombre: str

    def __init__(self, pesos: Pesos = Pesos(), motor: MotorReglas | None = None) -> None:
        self.pesos = pesos
        self.motor = motor or MotorReglas()

    @property
    def semilla(self) -> int | None:
        return None

    @abstractmethod
    def parametros(self) -> Mapping[str, object]:
        """Parámetros propios del algoritmo, para poder repetir la corrida."""

    @abstractmethod
    def _planificar(self, escenario: Escenario,
                    progreso: Progreso | None) -> tuple[Planificacion, tuple[Generacion, ...]]:
        """Construye el plan. Cada subclase aporta su estrategia."""

    def ejecutar(self, escenario: Escenario | None, progreso: Progreso | None = None) -> Ejecucion:
        copia = exigir_planificable(escenario).copia()
        inicio = perf_counter()
        plan, evolucion = self._planificar(copia, progreso)
        tiempo = perf_counter() - inicio
        # La factibilidad la decide siempre el motor de reglas, no el algoritmo.
        informe = self.motor.validar(copia, plan)
        aptitud = FuncionAptitud(copia, self.pesos)(plan, informe)
        return Ejecucion(
            algoritmo=self.nombre,
            parametros={**self.parametros(), "pesos": asdict(self.pesos)},
            semilla=self.semilla,
            escenario=copia,
            plan=plan,
            informe=informe,
            metricas=calcular_metricas(copia, plan, informe, aptitud, tiempo),
            fecha=datetime.now().replace(microsecond=0),
            evolucion=evolucion)
