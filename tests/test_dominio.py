"""Pruebas de recursos, actividades y escenario (RF-01 y RF-02)."""

import pytest

from conftest import hora, mecanico, trabajo
from motorx7.dominio import (
    Actividad,
    ErrorOperacion,
    ErrorValidacion,
    EstadoActividad,
    Intervalo,
    Prioridad,
    RecursoHumano,
)


def test_intervalo_con_inicio_despues_del_fin_es_invalido():
    with pytest.raises(ErrorValidacion):
        Intervalo(hora(12), hora(8))


def test_intervalos_que_solo_se_tocan_no_se_cruzan():
    assert not Intervalo(hora(8), hora(10)).se_cruza_con(Intervalo(hora(10), hora(11)))


@pytest.mark.parametrize("capacidad", [0, -1, 1.5, True])
def test_capacidad_debe_ser_entero_mayor_o_igual_a_1(capacidad):
    with pytest.raises(ErrorValidacion):
        mecanico(capacidad=capacidad)


def test_costo_negativo_es_invalido():
    with pytest.raises(ErrorValidacion):
        mecanico(costo=-1)


def test_habilidades_vacias_son_invalidas():
    with pytest.raises(ErrorValidacion):
        RecursoHumano("R001", "Ana", 1, 5000, {" "}, [Intervalo(hora(8), hora(12))])


def test_recurso_disponible_solo_dentro_de_su_horario():
    r = mecanico(desde=8, hasta=12)
    assert r.esta_disponible(Intervalo(hora(8), hora(12)))
    assert not r.esta_disponible(Intervalo(hora(11), hora(14)))  # ejemplo del enunciado


def test_polimorfismo_cada_recurso_se_describe_distinto(escenario_taller):
    descripciones = {r.describir() for r in escenario_taller.recursos()}
    assert len(descripciones) == 4


def test_id_de_recurso_duplicado(escenario_simple):
    with pytest.raises(ErrorValidacion, match="ID duplicado"):
        escenario_simple.agregar_recurso(mecanico("R001"))


def test_desactivar_recurso_no_lo_borra(escenario_simple):
    escenario_simple.desactivar_recurso("R001")
    assert escenario_simple.recurso("R001").activo is False
    assert escenario_simple.recursos_activos() == []


def test_duracion_cero_es_invalida():
    with pytest.raises(ErrorValidacion):
        trabajo("A001", minutos=0)


def test_fecha_limite_antes_del_inicio_es_invalida():
    with pytest.raises(ErrorValidacion):
        Actividad("A001", "x", 60, Prioridad.BAJA, hora(12), hora(8), trabajo("A").requisitos)


def test_actividad_no_puede_depender_de_si_misma():
    with pytest.raises(ErrorValidacion):
        trabajo("A001", dependencias={"A001"})


def test_dependencia_que_no_existe(escenario_simple):
    with pytest.raises(ErrorValidacion, match="no existen"):
        escenario_simple.agregar_actividad(trabajo("A003", dependencias={"A999"}))


def test_ciclo_de_dependencias_se_rechaza_con_la_cadena(escenario_simple):
    escenario_simple.agregar_actividad(trabajo("A004"))
    escenario_simple.agregar_actividad(trabajo("A005", dependencias={"A002", "A004"}))
    # Ejemplo del enunciado: A002 no puede depender de A005.
    with pytest.raises(ErrorValidacion, match="A002 → A005 → A002"):
        escenario_simple.editar_actividad(trabajo("A002", dependencias={"A005"}))
    assert escenario_simple.actividad("A002").dependencias == set()  # no se guardó


def test_solo_se_eliminan_actividades_pendientes(escenario_simple):
    escenario_simple.actividad("A001").estado = EstadoActividad.COMPLETADA
    with pytest.raises(ErrorOperacion):
        escenario_simple.eliminar_actividad("A001")


def test_no_se_elimina_una_actividad_de_la_que_dependen_otras(escenario_simple):
    escenario_simple.agregar_actividad(trabajo("A003", dependencias={"A002"}))
    with pytest.raises(ErrorOperacion, match="A003"):
        escenario_simple.eliminar_actividad("A002")


def test_la_copia_no_cambia_si_cambia_el_original(escenario_simple):
    copia = escenario_simple.copia()
    escenario_simple.desactivar_recurso("R001")
    assert copia.recurso("R001").activo is True
