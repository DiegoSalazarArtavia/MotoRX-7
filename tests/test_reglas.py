"""RF-03: cada regla tiene un caso que la viola; el plan correcto no viola ninguna."""

import pytest
from conftest import actividad, escenario, hora, plan, recurso, tramo

from motorx7.dominio import ErrorValidacion, Incidencia, Planificacion, Requisito, TipoRecurso
from motorx7.reglas import MotorReglas, Regla, ReglaDeclarativa


def base():
    """A002 depende de A001; R001 y R002 son mecánicos de frenos."""
    return escenario(
        [recurso("R001"), recurso("R002"), recurso("R003", habilidades=("aceite",)), recurso("R004", activo=False),
         recurso("R005", disponibilidad=[tramo(8, 12)]), recurso("R006", tipo="equipo")],
        [actividad("A001", 120), actividad("A002", 60, dependencias=("A001",), inicio=hora(9)),
         actividad("A003", 60, estado="cancelada")])


def reglas_violadas(e, p):
    return set(MotorReglas().validar(e, p).violaciones_por_regla())


def test_hay_nueve_restricciones_duras():
    assert [r.codigo for r in MotorReglas().reglas] == [f"R{n:02d}" for n in range(1, 10)]


def test_plan_correcto_es_factible():
    informe = MotorReglas().validar(base(), plan(("A001", "R001", 8, 10), ("A002", "R001", 10, 11)))
    assert informe.estado == "FACTIBLE" and informe.incidencias == () and informe.retrasos == ()


@pytest.mark.parametrize("asignaciones, esperadas", [
    ([("A999", "R001", 8, 10)], {"R01"}),
    ([("A001", "R999", 8, 10)], {"R01", "R06"}),
    ([("A001", "R004", 8, 10)], {"R02"}),
    ([("A001", "R003", 8, 10)], {"R03", "R06"}),
    ([("A001", "R006", 8, 10)], {"R03", "R06"}),  # un equipo no sustituye a un mecánico
    ([("A001", "R005", 11, 13)], {"R04"}),
    ([("A001", "R001", 8, 10), ("A002", "R001", 9, 10)], {"R05", "R07"}),
    ([("A001", ("R001", "R002"), 8, 10)], {"R06"}),
    ([("A001", (), 8, 10)], {"R06"}),
    ([("A002", "R001", 10, 11)], {"R07"}),
    ([("A001", "R001", 8, 10), ("A002", "R002", 8, 9)], {"R07", "R08"}),
    ([("A001", "R001", 8, 10), ("A001", "R002", 8, 10)], {"R09"}),
    ([("A001", ("R001", "R001"), 8, 10)], {"R09"}),
    ([("A001", "R001", 8, 9)], {"R09"}),
    ([("A003", "R001", 8, 9)], {"R09"}),
])
def test_cada_regla_detecta_su_violacion(asignaciones, esperadas):
    assert reglas_violadas(base(), plan(*asignaciones)) == esperadas


def test_conflicto_de_capacidad_informa_ids_e_interseccion():
    e = escenario([recurso("R001")], [actividad("A001", 240), actividad("A004", 180)])
    incidencia, = MotorReglas().validar(e, plan(("A001", "R001", 8, 12), ("A004", "R001", 10, 13))).incidencias
    assert incidencia.regla == "R05" and incidencia.recurso_id == "R001"
    assert incidencia.contexto == {"actividades": ["A001", "A004"], "superposicion": str(tramo(10, 12))}


def test_capacidad_dos_admite_dos_pero_no_tres():
    actividades = [actividad(f"A00{n}") for n in (1, 2, 3)]
    e = escenario([recurso(capacidad=2)], actividades)
    assert not reglas_violadas(e, plan(("A001", "R001", 8, 9), ("A002", "R001", 8, 9)))
    assert reglas_violadas(e, plan(*((a.id, "R001", 8, 9) for a in actividades))) == {"R05"}


def test_intervalos_que_solo_se_tocan_no_son_conflicto():
    e = escenario([recurso()], [actividad("A001"), actividad("A002")])
    assert not reglas_violadas(e, plan(("A001", "R001", 8, 9), ("A002", "R001", 9, 10)))


def test_requisitos_que_comparten_candidatos_necesitan_recursos_distintos():
    requisitos = (Requisito(TipoRecurso.HUMANO, {"frenos"}), Requisito(TipoRecurso.HUMANO, {"aceite"}))
    e = escenario([recurso("R001", habilidades=("frenos", "aceite")), recurso("R002"), recurso("R003")],
                  [actividad(requisitos=requisitos)])
    assert not reglas_violadas(e, plan(("A001", ("R001", "R002"), 8, 9)))
    assert reglas_violadas(e, plan(("A001", ("R002", "R003"), 8, 9))) == {"R06"}


def test_dependencia_completada_no_necesita_asignacion():
    e = escenario([recurso()], [actividad("A001", estado="completada"), actividad("A002", dependencias=("A001",))])
    assert not reglas_violadas(e, plan(("A002", "R001", 8, 9)))


def test_retraso_es_penalizacion_y_no_violacion():
    e = escenario([recurso()], [actividad(limite=hora(9))])
    informe = MotorReglas().validar(e, plan(("A001", "R001", 10, 11)))
    assert informe.factible and [(r.actividad_id, r.minutos) for r in informe.retrasos] == [("A001", 120)]


def test_se_agregan_reglas_sin_modificar_el_motor():
    class MaximoUna(Regla):
        codigo, nombre, clausula = "X01", "Máximo una asignación", ""

        def evaluar(self, hechos):
            return [Incidencia(self.codigo, "demasiadas")] if len(hechos.asignaciones) > 1 else []

    sin_tardes = ReglaDeclarativa("X02", "Sin tardes", "", lambda h: (
        Incidencia("X02", "tarde", s.actividad_id) for s in h.asignaciones if s.inicio.hour >= 12))
    original = MotorReglas()
    ampliado = original.con_regla(MaximoUna()).con_regla(sin_tardes)
    p = plan(("A001", "R001", 8, 10), ("A002", "R001", 13, 14))
    assert original.validar(base(), p).factible
    assert ampliado.validar(base(), p).violaciones_por_regla() == {"X01": 1, "X02": 1}
    with pytest.raises(ErrorValidacion):
        ampliado.con_regla(sin_tardes)


def test_plan_vacio_es_factible():
    assert MotorReglas().validar(base(), Planificacion()).factible
