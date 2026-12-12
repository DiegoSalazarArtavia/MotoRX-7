"""Compara hacer las mismas evaluaciones de forma secuencial y en paralelo (RF-07).

Una evaluación: con una semilla se arma un orden al azar de las actividades,
se construye el plan, se valida y se calcula su aptitud. Cada evaluación es
independiente de las demás, por eso se pueden repartir entre procesos.

Se usan procesos y no hilos: el trabajo es de cálculo y en Python el GIL no deja
que dos hilos calculen al mismo tiempo. Cada proceso recibe su propia copia del
escenario, así que no hay datos compartidos que se puedan dañar."""

from __future__ import annotations

import random
import time
from concurrent.futures import ProcessPoolExecutor
from dataclasses import dataclass
from functools import partial

from motorx7.algoritmos import calcular_aptitud, construir_plan, respetar_dependencias, revisar_escenario
from motorx7.dominio import ErrorValidacion, Escenario
from motorx7.reglas import MotorReglas


@dataclass
class Resultado:
    semilla: int
    aptitud: float | None
    error: str | None = None


@dataclass
class Medicion:
    modo: str
    procesos: int
    segundos: float
    resultados: list[Resultado]

    @property
    def fallos(self) -> int:
        return sum(1 for r in self.resultados if r.error)


def evaluar(escenario: Escenario, semilla: int) -> Resultado:
    """Una evaluación independiente. Si falla, se guarda el error y las demás siguen."""
    try:
        orden = sorted(a.id for a in escenario.actividades_pendientes())
        random.Random(semilla).shuffle(orden)
        plan = construir_plan(escenario, respetar_dependencias(orden, escenario))
        informe = MotorReglas().validar(escenario, plan)
        return Resultado(semilla, round(calcular_aptitud(escenario, plan, informe), 10))
    except Exception as error:  # se registra cualquier fallo para no detener a las demás
        return Resultado(semilla, None, str(error))


def ejecutar_secuencial(escenario: Escenario, semillas: list[int]) -> Medicion:
    inicio = time.perf_counter()  # reloj monotónico
    resultados = [evaluar(escenario, s) for s in semillas]
    return Medicion("secuencial", 1, time.perf_counter() - inicio, resultados)


def ejecutar_paralelo(escenario: Escenario, semillas: list[int], procesos: int) -> Medicion:
    """El tiempo incluye crear los procesos y enviarles los datos: es el costo real."""
    inicio = time.perf_counter()
    with ProcessPoolExecutor(max_workers=procesos) as grupo:
        # map devuelve los resultados en el mismo orden de las semillas.
        resultados = list(grupo.map(partial(evaluar, escenario), semillas))
    return Medicion("paralelo", procesos, time.perf_counter() - inicio, resultados)


@dataclass
class Comparacion:
    secuencial: Medicion
    paralelo: Medicion

    @property
    def aceleracion(self) -> float:
        return self.secuencial.segundos / self.paralelo.segundos

    @property
    def equivalentes(self) -> bool:
        return self.secuencial.resultados == self.paralelo.resultados

    @property
    def observacion(self) -> str:
        if self.aceleracion > 1:
            return (f"Aceleración de {self.aceleracion:.2f}×: repartir el trabajo compensó el costo "
                    f"de crear {self.paralelo.procesos} procesos.")
        return (f"Desaceleración ({self.aceleracion:.2f}×): la carga es muy pequeña y crear los procesos "
                "y enviarles los datos cuesta más de lo que se ahorra.")


def comparar_modos(escenario: Escenario | None, evaluaciones: int, procesos: int, semilla: int) -> Comparacion:
    revisar_escenario(escenario)
    if evaluaciones < 1:
        raise ErrorValidacion("evaluaciones", "debe ser 1 o más")
    if procesos < 1:
        raise ErrorValidacion("procesos", "debe ser 1 o más")
    semillas = [semilla + i for i in range(evaluaciones)]
    return Comparacion(ejecutar_secuencial(escenario, semillas), ejecutar_paralelo(escenario, semillas, procesos))
