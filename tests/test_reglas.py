"""Pruebas del motor de reglas (RF-03): cada regla, el informe y agregar reglas nuevas."""

import pytest

from conftest import hora, mecanico, trabajo
from motorx7.dominio import Asignacion, Escenario, EstadoActividad, Incidencia, Intervalo, Planificacion
from motorx7.reglas import MotorReglas, Regla


def plan(*asignaciones):
    return Planificacion([Asignacion(a, r, i, f) for a, r, i, f in asignaciones])


def codigos(escenario, p):
    return {i.regla for i in MotorReglas().validar(escenario, p).incidencias}


def test_hay_nueve_reglas():
    assert [r.codigo for r in MotorReglas().reglas] == [f"R0{n}" for n in range(1, 10)]


def test_plan_correcto_es_factible(escenario_simple):
    informe = MotorReglas().validar(escenario_simple, plan(("A001", ["R001"], hora(8), hora(9)),
                                                          ("A002", ["R001"], hora(9), hora(10))))
    assert informe.factible and informe.estado == "FACTIBLE"


@pytest.mark.parametrize("asignacion, regla", [
    (("A999", ["R001"], hora(8), hora(9)), "R01"),       # actividad que no existe
    (("A001", ["R999"], hora(8), hora(9)), "R01"),       # recurso que no existe
    (("A001", ["R001"], hora(11, 30), hora(12, 30)), "R04"),  # se sale del horario
    (("A001", ["R001"], hora(8), hora(10)), "R09"),      # duración distinta
    (("A001", [], hora(8), hora(9)), "R06"),             # le falta el recurso
])
def test_cada_regla_detecta_su_violacion(escenario_simple, asignacion, regla):
    assert regla in codigos(escenario_simple, plan(asignacion))


def test_recurso_inactivo(escenario_simple):
    escenario_simple.desactivar_recurso("R001")
    assert "R02" in codigos(escenario_simple, plan(("A001", ["R001"], hora(8), hora(9))))


def test_habilidad_incompatible(escenario_simple):
    escenario_simple.agregar_recurso(mecanico("R002", {"aceite"}))
    assert "R03" in codigos(escenario_simple, plan(("A001", ["R002"], hora(8), hora(9))))


def test_conflicto_de_capacidad_con_ids_y_tramo():
    # Ejemplo del enunciado: A001 08:00-12:00 y A004 10:00-13:00 en R001 (capacidad 1).
    e = Escenario("Enunciado", Intervalo(hora(8), hora(17)))
    e.agregar_recurso(mecanico("R001", desde=8, hasta=17))
    e.agregar_actividad(trabajo("A001", 240))
    e.agregar_actividad(trabajo("A004", 180))
    informe = MotorReglas().validar(e, plan(("A001", ["R001"], hora(8), hora(12)),
                                           ("A004", ["R001"], hora(10), hora(13))))
    r05 = [i for i in informe.incidencias if i.regla == "R05"]
    assert len(r05) == 1
    assert r05[0].contexto == {"actividades": ["A001", "A004"], "tramo": "11/01 10:00-12:00"}


def test_capacidad_dos_admite_dos_trabajos_a_la_vez(escenario_simple):
    escenario_simple.editar_recurso(mecanico("R001", capacidad=2))
    p = plan(("A001", ["R001"], hora(8), hora(9)), ("A002", ["R001"], hora(8), hora(9)))
    assert "R05" not in codigos(escenario_simple, p)


def test_dependencia_incumplida(escenario_simple):
    escenario_simple.agregar_actividad(trabajo("A003", dependencias={"A002"}))
    p = plan(("A002", ["R001"], hora(9), hora(10)), ("A003", ["R001"], hora(8), hora(9)))
    assert "R07" in codigos(escenario_simple, p)


def test_inicio_antes_del_permitido(escenario_simple):
    assert "R08" in codigos(escenario_simple, plan(("A001", ["R001"], hora(7), hora(8))))


def test_actividad_completada_no_se_planifica(escenario_simple):
    escenario_simple.actividad("A001").estado = EstadoActividad.COMPLETADA
    assert "R09" in codigos(escenario_simple, plan(("A001", ["R001"], hora(8), hora(9))))


def test_retraso_es_penalizacion_no_violacion(escenario_simple):
    escenario_simple.editar_actividad(trabajo("A001", limite=hora(9)))
    informe = MotorReglas().validar(escenario_simple, plan(("A001", ["R001"], hora(9), hora(10))))
    assert informe.factible
    assert informe.retrasos[0].minutos == 60


def test_validar_no_cambia_el_plan(escenario_simple):
    p = plan(("A001", ["R001"], hora(8), hora(9)))
    antes = list(p.asignaciones)
    MotorReglas().validar(escenario_simple, p)
    assert p.asignaciones == antes


def test_se_agrega_una_regla_sin_cambiar_el_motor(escenario_simple):
    tarde = Regla("X01", "Sin trabajos después de las 10", "empieza a las 10 o más tarde",
                  lambda e, p: [Incidencia("X01", "tarde", s.actividad_id) for s in p.asignaciones if s.inicio.hour >= 10])
    motor = MotorReglas()
    motor.agregar_regla(tarde)
    informe = motor.validar(escenario_simple, plan(("A001", ["R001"], hora(10), hora(11))))
    assert [i.regla for i in informe.incidencias] == ["X01"]
