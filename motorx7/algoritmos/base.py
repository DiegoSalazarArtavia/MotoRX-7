"""Clase base de los algoritmos. Los pasos comunes están aquí; cada algoritmo
solo escribe cómo arma su plan (método construir_plan)."""

from __future__ import annotations

import time
from abc import ABC, abstractmethod
from datetime import datetime

from motorx7.dominio import Ejecucion, ErrorOperacion, Escenario, Planificacion
from motorx7.funcional.metricas import calcular_metricas
from motorx7.reglas import MotorReglas

from .aptitud import calcular_aptitud


def revisar_escenario(escenario: Escenario | None) -> Escenario:
    if escenario is None:
        raise ErrorOperacion("Debe cargar o generar un escenario")
    if not escenario.recursos_activos():
        raise ErrorOperacion("El escenario no tiene recursos activos")
    if not escenario.actividades_pendientes():
        raise ErrorOperacion("El escenario no tiene actividades pendientes")
    return escenario


class Planificador(ABC):
    nombre: str

    def __init__(self) -> None:
        self.motor = MotorReglas()

    @abstractmethod
    def construir_plan(self, escenario: Escenario) -> tuple[Planificacion, list[dict]]:
        """Devuelve el plan y la evolución (lista vacía si el algoritmo no tiene generaciones)."""

    def parametros(self) -> dict:
        return {}

    def semilla(self) -> int | None:
        return None

    def ejecutar(self, escenario: Escenario | None) -> Ejecucion:
        copia = revisar_escenario(escenario).copia()
        inicio = time.perf_counter()
        plan, evolucion = self.construir_plan(copia)
        tiempo = time.perf_counter() - inicio
        # El algoritmo no decide si el plan es válido: lo decide el motor de reglas.
        informe = self.motor.validar(copia, plan)
        aptitud = calcular_aptitud(copia, plan, informe)
        return Ejecucion(
            algoritmo=self.nombre,
            fecha=datetime.now().replace(microsecond=0),
            semilla=self.semilla(),
            parametros=self.parametros(),
            escenario=copia,
            plan=plan,
            informe=informe,
            metricas=calcular_metricas(copia, plan, informe, aptitud, tiempo),
            evolucion=evolucion,
        )
