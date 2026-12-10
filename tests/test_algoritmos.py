"""RF-04, RF-05 y RF-09: heurística, genético, aptitud y comparación."""

from dataclasses import replace
from itertools import permutations
from random import Random

import pytest
from conftest import actividad, escenario, hora, plan, recurso, tramo

from motorx7.algoritmos import (
    Criterio,
    Evaluador,
    FuncionAptitud,
    ParametrosGeneticos,
    PlanificadorGenetico,
    PlanificadorInicial,
    recrear_planificador,
)
from motorx7.algoritmos.genetico import cromosoma_aleatorio, cruzar, describir, mutar, reparar
from motorx7.dominio import ErrorOperacion, ErrorValidacion, Incidencia, Planificacion, Prioridad, Requisito, TipoRecurso
from motorx7.escenarios import Tamano, caso_demostracion, generar, generar_escenario
from motorx7.funcional.metricas import comparar
from motorx7.persistencia import huella_escenario
from motorx7.reglas import MotorReglas, ReglaDeclarativa

RAPIDO = ParametrosGeneticos(poblacion=10, generaciones=8, semilla=7)


# --- Algoritmo inicial ------------------------------------------------------------------------

def test_asigna_el_primer_horario_valido():
    e = escenario([recurso(disponibilidad=[tramo(8, 12)])], [actividad(duracion=240)])
    s, = PlanificadorInicial().ejecutar(e).plan.asignaciones
    assert (s.inicio, s.fin, s.recursos) == (hora(8), hora(12), ("R001",))


def test_sin_horario_queda_pendiente_con_motivo():
    e = escenario([recurso(disponibilidad=[tramo(8, 12)])],
                  [actividad("A001", 240), actividad("A002", 240, prioridad=Prioridad.ALTA)])
    r = PlanificadorInicial().ejecutar(e)
    assert [s.actividad_id for s in r.plan.asignaciones] == ["A002"]
    assert "horario" in r.plan.pendientes["A001"] and r.informe.factible


def test_una_tarea_no_cruza_el_almuerzo():
    e = escenario([recurso(disponibilidad=[tramo(8, 12), tramo(13, 17)])],
                  [actividad("A001", 180, prioridad=Prioridad.ALTA), actividad("A002", 120)])
    assert PlanificadorInicial().ejecutar(e).plan.asignaciones[1].inicio == hora(13)


def test_motivos_por_habilidad_inactivo_y_dependencia():
    e = escenario([recurso("R001"), recurso("R002", habilidades=("aceite",), activo=False)],
                  [actividad("A001", requisitos=(Requisito(TipoRecurso.HUMANO, {"aceite"}),)),
                   actividad("A002", dependencias=("A001",)),
                   actividad("A003", requisitos=(Requisito(TipoRecurso.HUMANO, {"frenos"}, 2),)),
                   actividad("A004", estado="cancelada"), actividad("A005", dependencias=("A004",))])
    pendientes = PlanificadorInicial().ejecutar(e).plan.pendientes
    assert "aceite" in pendientes["A001"] and "A001" in pendientes["A002"]
    assert "suficientes" in pendientes["A003"] and "cancelada" in pendientes["A005"]
    assert "A004" not in pendientes


def test_criterio_de_orden_cambia_quien_va_primero():
    e = escenario([recurso()], [actividad("A001", limite=hora(10)), actividad("A002", prioridad=Prioridad.CRITICA)])
    primero = lambda c: PlanificadorInicial(c).ejecutar(e).plan.asignaciones[0].actividad_id  # noqa: E731
    assert (primero(Criterio.PRIORIDAD), primero(Criterio.FECHA)) == ("A002", "A001")


def test_dos_plazas_esperan_a_que_haya_dos_recursos_distintos():
    e = escenario([recurso("R001"), recurso("R002", disponibilidad=[tramo(10, 17)])],
                  [actividad(requisitos=(Requisito(TipoRecurso.HUMANO, {"frenos"}, 2),))])
    s, = PlanificadorInicial().ejecutar(e).plan.asignaciones
    assert s.inicio == hora(10) and set(s.recursos) == {"R001", "R002"}


@pytest.mark.parametrize("recursos, actividades", [
    ([], [actividad()]), ([recurso(activo=False)], [actividad()]), ([recurso()], []),
    ([recurso()], [actividad(estado="completada")]),
])
def test_rechaza_escenarios_sin_datos_planificables(recursos, actividades):
    with pytest.raises(ErrorOperacion):
        PlanificadorInicial().ejecutar(escenario(recursos, actividades))


def test_sin_escenario_indica_que_debe_cargarse():
    with pytest.raises(ErrorOperacion, match="Debe cargar o generar un escenario"):
        PlanificadorGenetico(RAPIDO).ejecutar(None)


@pytest.mark.parametrize("tamano", list(Tamano))
def test_inicial_factible_completo_y_determinista(tamano):
    e = generar_escenario(tamano, 2026)
    antes = huella_escenario(e)
    uno, dos = PlanificadorInicial().ejecutar(e), PlanificadorInicial().ejecutar(e)
    assert uno.plan == dos.plan and uno.informe.factible
    assert uno.metricas.asignadas + uno.metricas.pendientes == len(e.actividades)
    assert huella_escenario(e) == antes


# --- Aptitud ----------------------------------------------------------------------------------

def test_asignar_una_actividad_mas_siempre_mejora_la_aptitud():
    e = generar(30, 6, 5, semilla=3)
    completo = PlanificadorInicial().ejecutar(e).plan
    aptitud, motor = FuncionAptitud(e), MotorReglas()
    dependidas = {d for a in e.actividades.values() for d in a.dependencias}
    original = aptitud(completo, motor.validar(e, completo))
    for s in completo.asignaciones:
        if s.actividad_id not in dependidas:
            menor = Planificacion(tuple(x for x in completo.asignaciones if x != s))
            assert aptitud(menor, motor.validar(e, menor)) < original


def test_un_plan_inviable_nunca_supera_a_uno_factible():
    e = escenario([recurso()], [actividad("A001"), actividad("A002")])
    aptitud, motor = FuncionAptitud(e), MotorReglas()
    inviable = plan(("A001", "R001", 8, 9), ("A002", "R001", 8, 9))
    assert aptitud(inviable, motor.validar(e, inviable)) < 0
    assert aptitud(Planificacion(), motor.validar(e, Planificacion())) == 0


# --- Algoritmo genético -----------------------------------------------------------------------

@pytest.mark.parametrize("cambio", [
    {"poblacion": 1}, {"generaciones": 0}, {"prob_mutacion": 1.1}, {"prob_cruzamiento": -0.1},
    {"prob_mutacion": float("nan")}, {"elitismo": 40}, {"torneo": 0}, {"semilla": 1.5},
])
def test_parametros_geneticos_fuera_de_rango(cambio):
    with pytest.raises(ErrorValidacion):
        ParametrosGeneticos(**cambio)


def test_operadores_conservan_la_permutacion_y_las_dependencias():
    problema = Evaluador(generar(40, 8, 5, semilla=1)).problema
    rng = Random(5)
    for _ in range(50):
        hijo = cruzar(cromosoma_aleatorio(problema, rng), cromosoma_aleatorio(problema, rng), rng)
        hijo = reparar(mutar(hijo, problema, rng), problema)
        assert sorted(hijo.orden) == list(range(40))
        posicion = {a: p for p, a in enumerate(hijo.orden)}
        assert all(posicion[d] < posicion[a] for a in range(40) for d in problema.previas[a])
        assert all(0 <= g <= len(c) for a in range(40) for g, c in zip(hijo.preferencias[a], problema.candidatos[a]))


def test_todo_cromosoma_aleatorio_se_decodifica_en_un_plan_factible():
    for semilla in range(5):
        evaluador = Evaluador(generar(60, 12, 5, semilla))
        for n in range(10):
            p = evaluador.decodificar(cromosoma_aleatorio(evaluador.problema, Random(n)))
            assert MotorReglas().validar(evaluador.escenario, p).factible


def test_genetico_reproducible_y_dependiente_de_la_semilla():
    e = generar(40, 8, 3, semilla=2)
    a, b = PlanificadorGenetico(RAPIDO).ejecutar(e), PlanificadorGenetico(RAPIDO).ejecutar(e)
    otra = PlanificadorGenetico(replace(RAPIDO, semilla=8)).ejecutar(e)
    assert (a.plan, a.evolucion) == (b.plan, b.evolucion)
    assert a.evolucion != otra.evolucion


def test_la_mejor_aptitud_no_retrocede_ni_es_peor_que_la_inicial():
    e = generar(40, 8, 3, semilla=2)
    r = PlanificadorGenetico(RAPIDO).ejecutar(e)
    mejores = [g.mejor for g in r.evolucion]
    assert mejores == sorted(mejores) and r.metricas.aptitud == pytest.approx(mejores[-1])
    assert r.metricas.aptitud >= PlanificadorInicial().ejecutar(e).metricas.aptitud


def test_parada_por_paciencia_y_por_maximo():
    e = escenario([recurso()], [actividad()])
    assert PlanificadorGenetico(replace(RAPIDO, paciencia=3)).ejecutar(e).evolucion[-1].numero == 3
    assert PlanificadorGenetico(replace(RAPIDO, paciencia=0)).ejecutar(e).evolucion[-1].numero == 8


def test_alcanza_el_optimo_en_un_caso_enumerable():
    """Tres actividades, un recurso: se comparan las 6 secuencias posibles."""
    e = escenario([recurso()], [actividad("A001", 180, limite=hora(11)), actividad("A002", 60, limite=hora(9)),
                                actividad("A003", 120, Prioridad.BAJA, limite=hora(10))])
    evaluador = Evaluador(e)
    base = cromosoma_aleatorio(evaluador.problema, Random(0))
    sin_preferencias = replace(base, preferencias=((0,),) * 3)
    optimo = max(evaluador.evaluar(replace(sin_preferencias, orden=o)).aptitud for o in permutations(range(3)))
    assert PlanificadorGenetico(RAPIDO).ejecutar(e).metricas.aptitud == pytest.approx(optimo)


def test_genetico_elimina_el_retraso_del_caso_de_demostracion():
    e = caso_demostracion()
    inicial, genetico = PlanificadorInicial().ejecutar(e), PlanificadorGenetico(RAPIDO).ejecutar(e)
    assert (inicial.metricas.retraso_min, genetico.metricas.retraso_min) == (120, 0)
    assert inicial.metricas.costo == genetico.metricas.costo


def test_nunca_marca_factible_un_plan_con_conflictos():
    prohibir = ReglaDeclarativa("X01", "Nada es válido", "", lambda h: (
        Incidencia("X01", "no", s.actividad_id) for s in h.asignaciones))
    r = PlanificadorGenetico(RAPIDO, motor=MotorReglas().con_regla(prohibir)).ejecutar(
        escenario([recurso()], [actividad()]))
    assert not r.metricas.factible and r.metricas.aptitud < 0 and r.evolucion[0].factibles == 0


def test_cromosoma_interpretable():
    problema = Evaluador(caso_demostracion()).problema
    lectura = describir(cromosoma_aleatorio(problema, Random(1)), problema)
    assert [f["turno"] for f in lectura] == [1, 2, 3, 4, 5] and lectura[0]["actividad"].startswith("A")


def test_recrear_planificador_repite_el_plan():
    e = generar(20, 5, 5, semilla=4)
    for planificador in (PlanificadorInicial(Criterio.FECHA), PlanificadorGenetico(RAPIDO)):
        r = planificador.ejecutar(e)
        assert recrear_planificador(r).ejecutar(r.escenario).plan == r.plan


# --- Comparación ------------------------------------------------------------------------------

def con_metricas(**cambios):
    r = PlanificadorInicial().ejecutar(caso_demostracion())
    return replace(r, metricas=replace(r.metricas, **cambios))


def test_comparacion_calcula_ahorro_y_porcentaje():
    r = comparar(con_metricas(costo=100_000), con_metricas(costo=90_000), True)
    fila = next(f for f in r.filas if f.metrica.startswith("Costo"))
    assert (fila.diferencia, fila.porcentaje, fila.efecto) == (-10_000, -10, "mejoró")


def test_ahorro_con_menos_actividades_no_se_presenta_como_mejor():
    r = comparar(con_metricas(costo=100_000, asignadas=90), con_metricas(costo=90_000, asignadas=70), True)
    assert "20 actividad(es) menos" in r.conclusion and "no es mejor solo por costo" in r.conclusion


def test_comparacion_sin_mejora_denominador_cero_y_escenarios_distintos():
    igual = comparar(con_metricas(retraso_min=0), con_metricas(retraso_min=0), True)
    assert "no hubo mejora" in igual.conclusion
    assert next(f for f in igual.filas if f.metrica.startswith("Retraso")).porcentaje is None
    distinta = comparar(con_metricas(), con_metricas(), False)
    assert not distinta.valida and distinta.conclusion == "Comparación no válida."
