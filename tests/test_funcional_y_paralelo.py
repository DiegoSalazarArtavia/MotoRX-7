"""RF-06 y RF-07: funciones puras, equivalencia con lo imperativo y paralelismo."""

from dataclasses import dataclass

import pytest
from conftest import actividad, escenario, hora, plan, recurso, tramo

from motorx7.algoritmos import PlanificadorInicial
from motorx7.dominio import ErrorValidacion
from motorx7.escenarios import Tamano, generar, generar_escenario
from motorx7.funcional import imperativas, transformaciones as fn
from motorx7.paralelismo import (
    ComparacionParalela,
    EvaluarCromosoma,
    Medicion,
    ReplicaGenetica,
    Tarea,
    comparar_modos,
    ejecutar_paralelo,
    ejecutar_secuencial,
)


@pytest.mark.parametrize("tamano", list(Tamano))
def test_tres_operaciones_equivalentes_y_sin_mutacion(tamano):
    e = generar_escenario(tamano, 2026)
    e.desactivar_recurso("R002")
    asignaciones = PlanificadorInicial().ejecutar(e).plan.asignaciones
    casos = (("filtrar_activos", list(e.recursos.values())), ("agrupar_por_prioridad", list(e.actividades.values())),
             ("sumar_costos", list(map(fn.costo_asignacion(e.recursos), asignaciones))))
    for nombre, datos in casos:
        copia = list(datos)
        funcional, imperativa = getattr(fn, nombre), getattr(imperativas, nombre)
        assert funcional(datos) == imperativa(datos) == funcional(datos)
        assert datos == copia


def test_suma_de_costos_del_enunciado():
    costos = [1000, 2000, 3000]
    assert fn.sumar_costos(costos) == imperativas.sumar_costos(costos) == 6000
    assert costos == [1000, 2000, 3000] and fn.sumar_costos([]) == imperativas.sumar_costos([]) == 0


def test_funciones_de_orden_superior():
    pares_al_cuadrado = fn.componer(fn.filtrar(lambda x: x % 2 == 0), fn.transformar(lambda x: x * x),
                                    fn.ordenar_por(lambda x: x, descendente=True))
    assert pares_al_cuadrado([1, 2, 3, 4]) == (16, 4)
    assert fn.agrupar_por(len)(["a", "bb", "c"]) == {1: ("a", "c"), 2: ("bb",)}


def test_metricas_calculadas_a_mano():
    e = escenario([recurso("R001", costo=1000), recurso("R002", costo=3000, capacidad=2, disponibilidad=[tramo(8, 12)])],
                  [actividad("A001", 120), actividad("A002", 60, limite=hora(9))])
    s = plan(("A001", "R001", 8, 10), ("A002", "R002", 9, 10)).asignaciones
    assert fn.costo_total(e.recursos, s) == 5000
    assert fn.costo_por_recurso(e.recursos, s) == {"R001": 2000, "R002": 3000}
    assert fn.tareas_retrasadas(e.actividades, s) == (("A002", 60),)
    assert fn.utilizacion_por_recurso(e, s) == {"R001": 2 / 9, "R002": 1 / 8}
    assert fn.utilizacion_global(e, s) == 3 / 17


@dataclass(frozen=True)
class TareaConFallo(Tarea):
    def preparar(self, escenario):
        return None

    def ejecutar(self, contexto, semilla):
        if semilla == 2:
            raise ValueError("fallo provocado")
        return float(semilla), "x"


@pytest.mark.parametrize("tarea, cantidad", [(EvaluarCromosoma(), 12), (ReplicaGenetica(4, 2), 4)])
def test_secuencial_y_paralelo_dan_lo_mismo(tarea, cantidad):
    r = comparar_modos(generar(20, 5, 5, semilla=1), cantidad, 100, tarea, procesos=2)
    assert r.equivalentes and r.secuencial.fallos == 0
    assert [x.semilla for x in r.paralela.resultados] == list(range(100, 100 + cantidad))
    assert len({x.huella for x in r.secuencial.resultados}) > 1
    assert r.aceleracion == pytest.approx(r.secuencial.tiempo_s / r.paralela.tiempo_s)


def test_un_fallo_se_registra_sin_perder_los_demas():
    r = comparar_modos(generar(5, 5, 2, semilla=1), 4, 0, TareaConFallo(), procesos=2)
    assert r.equivalentes and r.paralela.fallos == 1
    assert r.paralela.resultados[2].error == "ValueError: fallo provocado"
    assert r.paralela.resultados[3].aptitud == 3


@pytest.mark.parametrize("paralelo, aceleracion, texto", [(5, 1.6, "Aceleración"), (10, 0.8, "Desaceleración")])
def test_interpretacion_de_la_aceleracion(paralelo, aceleracion, texto):
    r = ComparacionParalela(Medicion("secuencial", 1, 8, ()), Medicion("paralelo", 4, paralelo, ()))
    assert r.aceleracion == pytest.approx(aceleracion) and r.observacion.startswith(texto)


def test_parametros_invalidos_de_paralelismo():
    e = generar(5, 5, 2, semilla=1)
    with pytest.raises(ErrorValidacion):
        ejecutar_secuencial(e, 0, 1)
    with pytest.raises(ErrorValidacion):
        ejecutar_paralelo(e, 1, 1, procesos=0)
