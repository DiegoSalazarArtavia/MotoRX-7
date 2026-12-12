"""Algoritmo genético propio (RF-05). No usa bibliotecas de optimización.

Cromosoma: una lista con los ID de las actividades en el orden en que se acomodan.
Ejemplo: ["A002", "A001", "A003"]. Para convertirlo en plan (decodificar) se usa la
misma agenda del algoritmo inicial, siguiendo ese orden."""

from __future__ import annotations

import random
from dataclasses import dataclass

from motorx7.dominio import ErrorValidacion, Escenario, Planificacion

from .agenda import construir_plan, respetar_dependencias
from .aptitud import calcular_aptitud
from .base import Planificador

TAMANO_TORNEO = 3


@dataclass
class ParametrosGeneticos:
    poblacion: int = 30
    generaciones: int = 40
    prob_cruce: float = 0.8
    prob_mutacion: float = 0.2
    elitismo: int = 2
    semilla: int = 2026

    def __post_init__(self) -> None:
        if not 4 <= self.poblacion <= 500:
            raise ErrorValidacion("poblacion", "debe estar entre 4 y 500")
        if not 1 <= self.generaciones <= 1000:
            raise ErrorValidacion("generaciones", "debe estar entre 1 y 1000")
        if not 0 <= self.prob_cruce <= 1:
            raise ErrorValidacion("prob_cruce", "debe estar entre 0 y 1")
        if not 0 <= self.prob_mutacion <= 1:
            raise ErrorValidacion("prob_mutacion", "debe estar entre 0 y 1")
        if not 0 <= self.elitismo < self.poblacion:
            raise ErrorValidacion("elitismo", "debe ser 0 o más y menor que la población")


# ----- Operadores -----

def seleccion_por_torneo(poblacion: list[list[str]], aptitudes: list[float], rng: random.Random) -> list[str]:
    """Toma 3 cromosomas al azar y gana el de mejor aptitud."""
    elegidos = rng.sample(range(len(poblacion)), TAMANO_TORNEO)
    mejor = max(elegidos, key=lambda i: aptitudes[i])
    return poblacion[mejor]


def cruce_de_orden(madre: list[str], padre: list[str], rng: random.Random) -> list[str]:
    """Copia un pedazo de la madre en su lugar y completa con el resto en el orden del padre.
    Así cada actividad aparece exactamente una vez en el hijo."""
    i, j = sorted(rng.sample(range(len(madre)), 2)) if len(madre) > 1 else (0, 0)
    pedazo = madre[i:j + 1]
    resto = [a for a in padre if a not in pedazo]
    return resto[:i] + pedazo + resto[i:]


def mutacion_por_intercambio(cromosoma: list[str], rng: random.Random) -> list[str]:
    """Intercambia dos actividades de lugar."""
    hijo = list(cromosoma)
    if len(hijo) > 1:
        i, j = rng.sample(range(len(hijo)), 2)
        hijo[i], hijo[j] = hijo[j], hijo[i]
    return hijo


# ----- Algoritmo -----

class PlanificadorGenetico(Planificador):
    nombre = "Algoritmo genético"

    def __init__(self, parametros: ParametrosGeneticos | None = None) -> None:
        super().__init__()
        self.p = parametros or ParametrosGeneticos()

    def parametros(self) -> dict:
        return vars(self.p).copy()

    def semilla(self) -> int:
        return self.p.semilla

    def evaluar(self, escenario: Escenario, cromosoma: list[str]) -> float:
        """Decodifica el cromosoma, lo valida con el motor de reglas y calcula su aptitud."""
        plan = construir_plan(escenario, cromosoma)
        return calcular_aptitud(escenario, plan, self.motor.validar(escenario, plan))

    def construir_plan(self, escenario: Escenario) -> tuple[Planificacion, list[dict]]:
        rng = random.Random(self.p.semilla)
        ids = sorted(a.id for a in escenario.actividades_pendientes())

        # 1. Población inicial: órdenes al azar (reparados para respetar dependencias).
        poblacion = []
        for _ in range(self.p.poblacion):
            orden = list(ids)
            rng.shuffle(orden)
            poblacion.append(respetar_dependencias(orden, escenario))
        aptitudes = [self.evaluar(escenario, c) for c in poblacion]

        evolucion = []
        for generacion in range(1, self.p.generaciones + 1):
            # 2. Elitismo: los mejores pasan sin cambios.
            ranking = sorted(range(len(poblacion)), key=lambda i: aptitudes[i], reverse=True)
            nueva = [poblacion[i] for i in ranking[:self.p.elitismo]]
            nuevas_aptitudes = [aptitudes[i] for i in ranking[:self.p.elitismo]]

            # 3. Hijos: selección, cruce, mutación y reparación.
            while len(nueva) < self.p.poblacion:
                madre = seleccion_por_torneo(poblacion, aptitudes, rng)
                padre = seleccion_por_torneo(poblacion, aptitudes, rng)
                hijo = cruce_de_orden(madre, padre, rng) if rng.random() < self.p.prob_cruce else list(madre)
                if rng.random() < self.p.prob_mutacion:
                    hijo = mutacion_por_intercambio(hijo, rng)
                hijo = respetar_dependencias(hijo, escenario)
                nueva.append(hijo)
                nuevas_aptitudes.append(self.evaluar(escenario, hijo))

            poblacion, aptitudes = nueva, nuevas_aptitudes
            evolucion.append({"generacion": generacion, "mejor": max(aptitudes),
                              "promedio": sum(aptitudes) / len(aptitudes), "peor": min(aptitudes)})

        mejor = poblacion[max(range(len(poblacion)), key=lambda i: aptitudes[i])]
        return construir_plan(escenario, mejor), evolucion
