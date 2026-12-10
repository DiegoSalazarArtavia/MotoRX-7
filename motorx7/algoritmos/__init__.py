"""Algoritmos de planificación. No dependen de la interfaz ni de la persistencia."""

from motorx7.dominio import ErrorOperacion
from motorx7.dominio.ejecucion import Ejecucion

from .aptitud import FuncionAptitud, Pesos
from .base import Planificador
from .genetico import Evaluador, ParametrosGeneticos, PlanificadorGenetico
from .inicial import Criterio, PlanificadorInicial

__all__ = ["Criterio", "Evaluador", "FuncionAptitud", "ParametrosGeneticos", "Pesos", "Planificador",
           "PlanificadorGenetico", "PlanificadorInicial", "recrear_planificador"]


def recrear_planificador(ejecucion: Ejecucion) -> Planificador:
    """Planificador con los mismos parámetros y semilla, para comprobar la reproducibilidad."""
    parametros = dict(ejecucion.parametros)
    pesos = Pesos(**parametros.pop("pesos"))
    if ejecucion.algoritmo == PlanificadorInicial.nombre:
        return PlanificadorInicial(Criterio(parametros["criterio"]), pesos)
    if ejecucion.algoritmo == PlanificadorGenetico.nombre:
        return PlanificadorGenetico(ParametrosGeneticos(**parametros), pesos)
    raise ErrorOperacion(f"Algoritmo desconocido: {ejecucion.algoritmo}")
