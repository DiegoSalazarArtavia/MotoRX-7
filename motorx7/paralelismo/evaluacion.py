"""Evaluaciones independientes en modo secuencial y con procesos.

Se usan procesos y no hilos porque el trabajo es de CPU y el GIL de CPython impide que
varios hilos ejecuten bytecode a la vez. Cada proceso recibe su propia copia del
escenario al arrancar; no hay estado mutable compartido y, por tanto, tampoco carreras.
"""

from __future__ import annotations

import os
from abc import ABC, abstractmethod
from collections.abc import Callable
from concurrent.futures import ProcessPoolExecutor, as_completed
from dataclasses import dataclass, field
from random import Random
from time import perf_counter
from typing import Any

from motorx7.algoritmos import Evaluador, ParametrosGeneticos, PlanificadorGenetico
from motorx7.algoritmos.genetico import cromosoma_aleatorio
from motorx7.dominio import ErrorOperacion, ErrorValidacion, Escenario, exigir_planificable
from motorx7.persistencia.serializacion import huella_plan

Avance = Callable[[int, int], None]


class Tarea(ABC):
    """Trabajo independiente identificado por su semilla."""

    @abstractmethod
    def preparar(self, escenario: Escenario) -> Any:
        """Se llama una vez por proceso; su resultado se reutiliza en cada evaluación."""

    @abstractmethod
    def ejecutar(self, contexto: Any, semilla: int) -> tuple[float, str]:
        """Devuelve (aptitud, huella del plan)."""


@dataclass(frozen=True)
class EvaluarCromosoma(Tarea):
    """Grano fino: decodificar, validar y puntuar un cromosoma aleatorio."""

    def preparar(self, escenario: Escenario) -> Evaluador:
        return Evaluador(escenario)

    def ejecutar(self, contexto: Evaluador, semilla: int) -> tuple[float, str]:
        cromosoma = cromosoma_aleatorio(contexto.problema, Random(semilla))
        return contexto.evaluar(cromosoma).aptitud, huella_plan(contexto.decodificar(cromosoma))


@dataclass(frozen=True)
class ReplicaGenetica(Tarea):
    """Grano grueso: una corrida completa (corta) del genético por semilla."""

    poblacion: int = 12
    generaciones: int = 8

    def preparar(self, escenario: Escenario) -> Escenario:
        return escenario

    def ejecutar(self, contexto: Escenario, semilla: int) -> tuple[float, str]:
        parametros = ParametrosGeneticos(self.poblacion, self.generaciones, paciencia=0, semilla=semilla)
        ejecucion = PlanificadorGenetico(parametros).ejecutar(contexto)
        return ejecucion.metricas.aptitud, huella_plan(ejecucion.plan)


@dataclass(frozen=True, slots=True)
class Resultado:
    indice: int
    semilla: int
    aptitud: float | None
    huella: str | None
    error: str | None = None
    duracion_s: float = field(default=0.0, compare=False)  # no participa en la equivalencia


@dataclass(frozen=True)
class Medicion:
    modo: str
    procesos: int
    tiempo_s: float
    resultados: tuple[Resultado, ...]

    @property
    def fallos(self) -> int:
        return sum(r.error is not None for r in self.resultados)


@dataclass(frozen=True)
class ComparacionParalela:
    secuencial: Medicion
    paralela: Medicion

    @property
    def aceleracion(self) -> float:
        return self.secuencial.tiempo_s / self.paralela.tiempo_s

    @property
    def eficiencia(self) -> float:
        return self.aceleracion / self.paralela.procesos

    @property
    def equivalentes(self) -> bool:
        return self.secuencial.resultados == self.paralela.resultados

    @property
    def observacion(self) -> str:
        a = self.aceleracion
        if a > 1.05:
            return (f"Aceleración de {a:.2f}×: el reparto compensó el costo de crear {self.paralela.procesos} "
                    f"procesos y transferir datos (eficiencia {self.eficiencia:.0%}).")
        if a >= 0.95:
            return f"Sin diferencia apreciable ({a:.2f}×): la ganancia y la sobrecarga se compensan."
        return (f"Desaceleración ({a:.2f}×): la carga es muy pequeña para compensar la creación de "
                "procesos y la transferencia de datos.")


def _evaluar(tarea: Tarea, contexto: Any, indice: int, semilla: int) -> Resultado:
    """Un fallo se registra en su resultado y no detiene a los demás."""
    inicio = perf_counter()
    try:
        aptitud, huella = tarea.ejecutar(contexto, semilla)
    except Exception as error:  # noqa: BLE001 - frontera: cualquier fallo debe quedar registrado
        return Resultado(indice, semilla, None, None, f"{type(error).__name__}: {error}", perf_counter() - inicio)
    return Resultado(indice, semilla, aptitud, huella, None, perf_counter() - inicio)


def _validar(evaluaciones: int, semilla: int) -> None:
    if type(evaluaciones) is not int or evaluaciones < 1:
        raise ErrorValidacion("evaluaciones", "debe ser un entero mayor o igual a 1")
    if type(semilla) is not int:
        raise ErrorValidacion("semilla", "debe ser un entero")


def ejecutar_secuencial(escenario: Escenario, evaluaciones: int, semilla: int, tarea: Tarea = EvaluarCromosoma(),
                        avance: Avance | None = None) -> Medicion:
    exigir_planificable(escenario)
    _validar(evaluaciones, semilla)
    inicio = perf_counter()
    contexto = tarea.preparar(escenario)
    resultados = []
    for i in range(evaluaciones):
        resultados.append(_evaluar(tarea, contexto, i, semilla + i))
        if avance:
            avance(i + 1, evaluaciones)
    return Medicion("secuencial", 1, perf_counter() - inicio, tuple(resultados))


# Variables propias de cada proceso trabajador; el proceso principal nunca las usa.
_tarea: Tarea | None = None
_contexto: Any = None


def _iniciar_trabajador(tarea: Tarea, escenario: Escenario) -> None:
    global _tarea, _contexto
    _tarea, _contexto = tarea, tarea.preparar(escenario)


def _evaluar_lote(lote: list[tuple[int, int]]) -> list[Resultado]:
    assert _tarea is not None
    return [_evaluar(_tarea, _contexto, indice, semilla) for indice, semilla in lote]


def ejecutar_paralelo(escenario: Escenario, evaluaciones: int, semilla: int, tarea: Tarea = EvaluarCromosoma(),
                      procesos: int | None = None, avance: Avance | None = None) -> Medicion:
    """El tiempo incluye crear y cerrar los procesos: es el costo real de paralelizar."""
    exigir_planificable(escenario)
    _validar(evaluaciones, semilla)
    procesos = (os.cpu_count() or 1) if procesos is None else procesos
    if type(procesos) is not int or not 1 <= procesos <= 61:  # 61: límite de Windows
        raise ErrorValidacion("procesos", "debe ser un entero entre 1 y 61")
    trabajos = [(i, semilla + i) for i in range(evaluaciones)]
    # Lotes: menos mensajes entre procesos, sin perder el balance de carga.
    tamano = max(1, evaluaciones // (procesos * 4))
    lotes = [trabajos[i:i + tamano] for i in range(0, evaluaciones, tamano)]
    inicio = perf_counter()
    resultados: list[Resultado] = []
    try:
        with ProcessPoolExecutor(procesos, initializer=_iniciar_trabajador,
                                 initargs=(tarea, escenario)) as ejecutor:
            for futuro in as_completed([ejecutor.submit(_evaluar_lote, lote) for lote in lotes]):
                resultados.extend(futuro.result())
                if avance:
                    avance(len(resultados), evaluaciones)
    except (OSError, RuntimeError) as error:  # BrokenProcessPool es RuntimeError
        raise ErrorOperacion(f"Falló la ejecución paralela: {error}") from error
    tiempo = perf_counter() - inicio
    return Medicion("paralelo", procesos, tiempo, tuple(sorted(resultados, key=lambda r: r.indice)))


def comparar_modos(escenario: Escenario, evaluaciones: int, semilla: int, tarea: Tarea = EvaluarCromosoma(),
                   procesos: int | None = None) -> ComparacionParalela:
    return ComparacionParalela(ejecutar_secuencial(escenario, evaluaciones, semilla, tarea),
                               ejecutar_paralelo(escenario, evaluaciones, semilla, tarea, procesos))
