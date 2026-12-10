"""RF-01 y RF-02: invariantes de recursos, actividades y escenarios."""

from dataclasses import FrozenInstanceError, replace

import pytest
from conftest import actividad, escenario, hora, recurso, tramo

from motorx7.dominio import (
    ErrorCicloDependencias,
    ErrorEscenario,
    ErrorIdDuplicado,
    ErrorOperacion,
    ErrorReferencia,
    ErrorValidacion,
    Escenario,
    Intervalo,
    Recurso,
    Requisito,
    TipoRecurso,
    buscar_ciclo,
    crear_recurso,
    emparejar,
)


@pytest.mark.parametrize("cambios, campo", [
    ({"capacidad": 0}, "capacidad"), ({"capacidad": 1.5}, "capacidad"), ({"capacidad": True}, "capacidad"),
    ({"costo": -1}, "costo_hora"), ({"costo": float("nan")}, "costo_hora"), ({"habilidades": ()}, "habilidades"),
    ({"habilidades": (" ",)}, "habilidades"), ({"id": " "}, "id"), ({"tipo": "robot"}, "tipo"),
])
def test_recurso_invalido_indica_el_campo(cambios, campo):
    with pytest.raises(ErrorValidacion) as error:
        recurso(**cambios)
    assert error.value.campo == campo


def test_recurso_acepta_los_limites():
    r = recurso(capacidad=1, costo=0)
    assert (r.capacidad, r.costo_hora) == (1, 0)


@pytest.mark.parametrize("inicio, fin", [(12, 8), (8, 8)])
def test_intervalo_exige_inicio_anterior_al_fin(inicio, fin):
    with pytest.raises(ErrorValidacion):
        Intervalo(hora(inicio), hora(fin))


def test_disponibilidad_une_contiguos_y_rechaza_superpuestos():
    assert recurso(disponibilidad=[tramo(10, 12), tramo(8, 10)]).disponibilidad == (tramo(8, 12),)
    with pytest.raises(ErrorValidacion, match="superpuestos"):
        recurso(disponibilidad=[tramo(8, 11), tramo(10, 12)])


def test_disponibilidad_debe_cubrir_toda_la_tarea():
    r002 = recurso("R002", disponibilidad=[tramo(8, 12)])
    assert not r002.cubre(hora(11), hora(14))
    assert r002.cubre(hora(8), hora(12))


def test_recurso_es_abstracto_y_cada_tipo_se_describe_distinto():
    with pytest.raises(TypeError):
        Recurso("R", "x", 1, 0, {"a"}, (tramo(8, 9),))
    descripciones = {recurso(tipo=t).describir_ocupacion() for t in TipoRecurso}
    assert len(descripciones) == 3


def test_entidades_inmutables_y_colecciones_de_solo_lectura():
    e = escenario([recurso()], [actividad()])
    with pytest.raises(FrozenInstanceError):
        e.recursos["R001"].capacidad = 9
    with pytest.raises(TypeError):
        e.recursos["R002"] = recurso("R002")


def test_id_de_recurso_duplicado():
    e = escenario([recurso()], [])
    with pytest.raises(ErrorIdDuplicado, match="ID duplicado"):
        e.agregar_recurso(recurso("R001", costo=5))
    assert e.recursos["R001"].costo_hora == 1000


def test_desactivar_no_borra_ni_afecta_copias_anteriores():
    e = escenario([recurso()], [])
    copia = e.copia()
    e.desactivar_recurso("R001")
    assert not e.recursos["R001"].activo and copia.recursos["R001"].activo


def test_consulta_refleja_lo_guardado():
    e = escenario([recurso()], [])
    editado = recurso(costo=2500, capacidad=3)
    e.actualizar_recurso(editado)
    assert e.recursos["R001"] == editado
    with pytest.raises(ErrorReferencia):
        e.actualizar_recurso(recurso("R999"))


@pytest.mark.parametrize("cambios, campo", [
    ({"duracion": 0}, "duracion"), ({"duracion": -5}, "duracion"), ({"prioridad": "urgente"}, "prioridad"),
    ({"estado": "perdida"}, "estado"), ({"inicio": hora(17), "limite": hora(8)}, "fecha_limite"),
    ({"dependencias": ("A001",)}, "dependencias"),
])
def test_actividad_invalida_indica_el_campo(cambios, campo):
    with pytest.raises(ErrorValidacion) as error:
        actividad(**cambios)
    assert error.value.campo == campo


def test_cantidad_de_recursos_minima():
    with pytest.raises(ErrorValidacion):
        Requisito(TipoRecurso.HUMANO, {"frenos"}, 0)


def test_ciclo_se_rechaza_con_su_cadena_y_sin_cambios():
    e = escenario([], [actividad("A002"), actividad("A004"), actividad("A005", dependencias=("A002", "A004"))])
    with pytest.raises(ErrorCicloDependencias) as error:
        e.actualizar_actividad(replace(e.actividades["A002"], dependencias={"A005"}))
    assert set(error.value.cadena) == {"A002", "A005"} and error.value.cadena[0] == error.value.cadena[-1]
    assert not e.actividades["A002"].dependencias


def test_ciclo_largo_no_agota_la_pila():
    grafo = {str(i): {str(i + 1)} for i in range(5000)}
    assert buscar_ciclo(grafo) is None
    assert len(buscar_ciclo({**grafo, "5000": {"0"}})) == 5002


def test_dependencia_inexistente():
    with pytest.raises(ErrorReferencia, match="A999"):
        escenario([], []).agregar_actividad(actividad(dependencias=("A999",)))


def test_eliminar_solo_pendientes_y_sin_dejar_huerfanas():
    e = escenario([], [actividad("A001"), actividad("A002", dependencias=("A001",)),
                       actividad("A003", estado="completada")])
    with pytest.raises(ErrorOperacion, match="A002"):
        e.eliminar_actividad("A001")
    with pytest.raises(ErrorOperacion, match="completada"):
        e.eliminar_actividad("A003")
    e.eliminar_actividad("A002")
    e.eliminar_actividad("A001")
    assert list(e.actividades) == ["A003"]


def test_carga_masiva_reporta_todos_los_errores():
    with pytest.raises(ErrorEscenario) as error:
        Escenario.construir("x", tramo(8, 17), [recurso(), recurso()], [actividad(dependencias=("A9",))])
    assert len(error.value.errores) == 2


def test_emparejar_reubica_cuando_hace_falta():
    assert emparejar([["a", "b"], ["a"]]) == ["b", "a"]
    assert emparejar([["a"], ["a"]]) is None


def test_fabrica_crea_la_subclase_correcta():
    assert type(crear_recurso("equipo", id="E", nombre="Elevador", capacidad=1, costo_hora=1,
                              habilidades=["elevación"], disponibilidad=[tramo(8, 9)])).__name__ == "Equipo"
