"""Pruebas de la parte funcional (RF-06), la comparación (RF-09) y el paralelismo (RF-07)."""

from conftest import mecanico
from motorx7.algoritmos import ParametrosGeneticos, PlanificadorGenetico, PlanificadorInicial
from motorx7.escenarios import Tamano, generar_escenario
from motorx7.funcional import imperativas
from motorx7.funcional import transformaciones as funcional
from motorx7.funcional.metricas import comparar
from motorx7.paralelismo import comparar_modos


def test_costo_total_ejemplo_del_enunciado():
    costos = [1000, 2000, 3000]
    assert funcional.costo_total(costos) == imperativas.costo_total(costos) == 6000
    assert funcional.costo_total(costos) == 6000  # dos veces, mismo resultado
    assert costos == [1000, 2000, 3000]  # la lista no cambió


def test_filtrar_activos_es_igual_en_las_dos_versiones():
    inactivo = mecanico("R002")
    inactivo.activo = False
    recursos = [mecanico("R001"), inactivo]
    assert funcional.recursos_activos(recursos) == imperativas.recursos_activos(recursos) == [recursos[0]]
    assert len(recursos) == 2


def test_agrupar_por_prioridad_es_igual_en_las_dos_versiones():
    actividades = generar_escenario(Tamano.MEDIANO, 2026).actividades()
    assert funcional.actividades_por_prioridad(actividades) == imperativas.actividades_por_prioridad(actividades)


def test_componer_aplica_las_funciones_en_orden():
    sumar_uno_y_duplicar = funcional.componer(lambda x: x + 1, lambda x: x * 2)
    assert sumar_uno_y_duplicar(3) == 8


def test_metricas_de_un_plan(escenario_taller):
    ejecucion = PlanificadorInicial().ejecutar(escenario_taller)
    retrasadas = funcional.tareas_retrasadas(ejecucion.escenario, ejecucion.plan)
    assert retrasadas == [("A002", 120)]
    assert sum(funcional.costo_por_recurso(ejecucion.escenario, ejecucion.plan).values()) == ejecucion.metricas.costo


def test_comparacion_indica_mejora_y_conclusion(escenario_taller):
    inicial = PlanificadorInicial().ejecutar(escenario_taller)
    genetico = PlanificadorGenetico(ParametrosGeneticos(poblacion=10, generaciones=10)).ejecutar(escenario_taller)
    filas, conclusion = comparar(inicial, genetico)
    retraso = next(f for f in filas if f.metrica == "Retraso (min)")
    assert retraso.diferencia == -120 and retraso.resultado == "mejoró"
    assert "mejoró" in conclusion


def test_comparacion_de_escenarios_distintos_no_es_valida(escenario_taller, escenario_simple):
    filas, conclusion = comparar(PlanificadorInicial().ejecutar(escenario_taller),
                                 PlanificadorInicial().ejecutar(escenario_simple))
    assert filas == [] and "no es válida" in conclusion


def test_secuencial_y_paralelo_dan_los_mismos_resultados():
    resultado = comparar_modos(generar_escenario(Tamano.PEQUENO, 2026), evaluaciones=8, procesos=2, semilla=1)
    assert resultado.equivalentes
    assert resultado.secuencial.fallos == resultado.paralelo.fallos == 0
    assert resultado.aceleracion > 0
