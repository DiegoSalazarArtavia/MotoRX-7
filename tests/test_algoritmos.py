"""Pruebas del algoritmo inicial, la aptitud y el genético (RF-04 y RF-05)."""

import random

import pytest

from conftest import hora, trabajo
from motorx7.algoritmos import (
    ParametrosGeneticos,
    PlanificadorGenetico,
    PlanificadorInicial,
    calcular_aptitud,
    construir_plan,
)
from motorx7.algoritmos.genetico import cruce_de_orden, mutacion_por_intercambio
from motorx7.dominio import ErrorOperacion, ErrorValidacion, Planificacion, Prioridad
from motorx7.escenarios import Tamano, generar_escenario
from motorx7.reglas import MotorReglas


def test_inicial_asigna_el_primer_horario_libre(escenario_simple):
    plan = PlanificadorInicial().ejecutar(escenario_simple).plan
    horarios = [(s.actividad_id, s.inicio.hour, s.fin.hour) for s in plan.asignaciones]
    assert horarios == [("A001", 8, 9), ("A002", 9, 10)]


def test_inicial_respeta_la_prioridad(escenario_simple):
    escenario_simple.editar_actividad(trabajo("A002", prioridad=Prioridad.CRITICA))
    plan = PlanificadorInicial().ejecutar(escenario_simple).plan
    assert plan.asignaciones[0].actividad_id == "A002"


def test_sin_horario_queda_pendiente_con_motivo(escenario_simple):
    escenario_simple.agregar_actividad(trabajo("A003", minutos=180))  # solo quedan 2 horas libres
    plan = PlanificadorInicial().ejecutar(escenario_simple).plan
    assert "A003" in plan.pendientes and "horario" in plan.pendientes["A003"]


def test_sin_habilidad_queda_pendiente_con_motivo(escenario_simple):
    escenario_simple.agregar_actividad(trabajo("A003", habilidad="pintura"))
    plan = PlanificadorInicial().ejecutar(escenario_simple).plan
    assert "recursos" in plan.pendientes["A003"]


def test_no_usa_recursos_desactivados(escenario_simple):
    escenario_simple.desactivar_recurso("R001")
    with pytest.raises(ErrorOperacion, match="recursos activos"):
        PlanificadorInicial().ejecutar(escenario_simple)


def test_sin_escenario_pide_cargarlo():
    with pytest.raises(ErrorOperacion, match="Debe cargar o generar un escenario"):
        PlanificadorInicial().ejecutar(None)


def test_un_trabajo_no_se_parte_en_el_almuerzo(escenario_taller):
    plan = PlanificadorInicial().ejecutar(escenario_taller).plan
    for s in plan.asignaciones:
        assert not (s.inicio.hour < 12 < s.fin.hour or (s.inicio.hour < 12 and s.fin.hour == 12 and s.fin.minute))


@pytest.mark.parametrize("tamano", list(Tamano))
def test_inicial_es_factible_y_reproducible(tamano):
    escenario = generar_escenario(tamano, 2026)
    primera = PlanificadorInicial().ejecutar(escenario)
    segunda = PlanificadorInicial().ejecutar(escenario)
    assert primera.metricas.factible
    assert primera.plan.asignaciones == segunda.plan.asignaciones


def test_asignar_una_actividad_mas_sube_la_aptitud(escenario_simple):
    motor = MotorReglas()
    completo = construir_plan(escenario_simple, ["A001", "A002"])
    incompleto = Planificacion(completo.asignaciones[:1], {"A002": "quitada a propósito"})
    nota_completo = calcular_aptitud(escenario_simple, completo, motor.validar(escenario_simple, completo))
    nota_incompleto = calcular_aptitud(escenario_simple, incompleto, motor.validar(escenario_simple, incompleto))
    assert nota_completo > nota_incompleto


def test_plan_con_violaciones_tiene_aptitud_negativa(escenario_simple):
    plan = construir_plan(escenario_simple, ["A001", "A002"])
    plan.asignaciones[1].inicio = plan.asignaciones[0].inicio  # ahora chocan
    plan.asignaciones[1].fin = plan.asignaciones[0].fin
    assert calcular_aptitud(escenario_simple, plan, MotorReglas().validar(escenario_simple, plan)) < 0


@pytest.mark.parametrize("cambio", [{"poblacion": 2}, {"generaciones": 0}, {"prob_cruce": 1.5},
                                    {"prob_mutacion": -0.1}, {"elitismo": 30}])
def test_parametros_fuera_de_rango(cambio):
    with pytest.raises(ErrorValidacion):
        ParametrosGeneticos(**cambio)


def test_cruce_de_orden_no_repite_ni_pierde_actividades():
    rng = random.Random(1)
    madre, padre = ["A", "B", "C", "D", "E"], ["E", "D", "C", "B", "A"]
    for _ in range(20):
        assert sorted(cruce_de_orden(madre, padre, rng)) == madre


def test_mutacion_solo_cambia_el_orden():
    hijo = mutacion_por_intercambio(["A", "B", "C"], random.Random(1))
    assert sorted(hijo) == ["A", "B", "C"] and hijo != ["A", "B", "C"]


def test_genetico_quita_el_retraso_del_caso_de_demostracion(escenario_taller):
    inicial = PlanificadorInicial().ejecutar(escenario_taller).metricas
    genetico = PlanificadorGenetico(ParametrosGeneticos(poblacion=10, generaciones=10)).ejecutar(escenario_taller)
    assert inicial.retraso == 120  # los frenos toman el elevador primero y el aceite sale tarde
    assert genetico.metricas.retraso == 0 and genetico.metricas.factible


def test_genetico_con_la_misma_semilla_da_el_mismo_resultado():
    escenario = generar_escenario(Tamano.PEQUENO, 2026)
    p = ParametrosGeneticos(poblacion=8, generaciones=5, semilla=7)
    a = PlanificadorGenetico(p).ejecutar(escenario)
    b = PlanificadorGenetico(p).ejecutar(escenario)
    assert a.plan.asignaciones == b.plan.asignaciones and a.evolucion == b.evolucion


def test_genetico_registra_la_evolucion_y_el_mejor_no_baja():
    escenario = generar_escenario(Tamano.PEQUENO, 2026)
    ejecucion = PlanificadorGenetico(ParametrosGeneticos(poblacion=10, generaciones=8)).ejecutar(escenario)
    mejores = [g["mejor"] for g in ejecucion.evolucion]
    assert len(mejores) == 8
    assert mejores == sorted(mejores)  # gracias al elitismo nunca empeora
