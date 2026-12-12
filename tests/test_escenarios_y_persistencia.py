"""Pruebas del generador (RF-08) y de la persistencia (RF-10)."""

import json
import sqlite3

import pytest

from motorx7.algoritmos import PlanificadorInicial
from motorx7.dominio import ErrorPersistencia
from motorx7.escenarios import Tamano, generar_escenario
from motorx7.persistencia import Repositorio, exportar_escenario, importar_escenario
from motorx7.persistencia.convertir import escenario_a_dict


@pytest.mark.parametrize("tamano, actividades, recursos", [
    (Tamano.PEQUENO, 20, 5), (Tamano.MEDIANO, 100, 20), (Tamano.GRANDE, 500, 50)])
def test_genera_la_cantidad_exacta(tamano, actividades, recursos):
    e = generar_escenario(tamano, 2026)
    assert len(e.actividades()) == actividades and len(e.recursos()) == recursos


def test_misma_semilla_mismos_datos_y_otra_semilla_otros_datos():
    a = escenario_a_dict(generar_escenario(Tamano.MEDIANO, 2026))
    b = escenario_a_dict(generar_escenario(Tamano.MEDIANO, 2026))
    c = escenario_a_dict(generar_escenario(Tamano.MEDIANO, 2027))
    assert a == b and a != c


def test_exportar_e_importar_json_da_el_mismo_escenario():
    e = generar_escenario(Tamano.PEQUENO, 2026)
    assert escenario_a_dict(importar_escenario(exportar_escenario(e))) == escenario_a_dict(e)


def test_importar_con_errores_no_carga_nada():
    datos = escenario_a_dict(generar_escenario(Tamano.PEQUENO, 2026))
    datos["recursos"][0]["capacidad"] = 0
    datos["actividades"][0]["dependencias"] = ["A999"]
    with pytest.raises(ErrorPersistencia) as error:
        importar_escenario(json.dumps(datos))
    assert "capacidad" in str(error.value) and "A001" in str(error.value)


def test_guardar_cerrar_y_abrir_una_ejecucion(tmp_path, escenario_taller):
    ruta = tmp_path / "prueba.db"
    guardada = Repositorio(ruta).guardar_ejecucion(PlanificadorInicial().ejecutar(escenario_taller))
    assert guardada.id == "E001"
    abierta = Repositorio(ruta).abrir_ejecucion("E001")  # otra conexión, como al reabrir la app
    assert abierta.plan.asignaciones == guardada.plan.asignaciones
    assert abierta.metricas == guardada.metricas
    assert abierta.parametros == guardada.parametros


def test_guardar_y_abrir_un_escenario(tmp_path):
    repo = Repositorio(tmp_path / "prueba.db")
    e = generar_escenario(Tamano.PEQUENO, 2026)
    id = repo.guardar_escenario(e)
    assert escenario_a_dict(repo.abrir_escenario(id)) == escenario_a_dict(e)


def test_ejecucion_danada_da_un_error_controlado(tmp_path, escenario_taller):
    ruta = tmp_path / "prueba.db"
    Repositorio(ruta).guardar_ejecucion(PlanificadorInicial().ejecutar(escenario_taller))
    with sqlite3.connect(ruta) as bd:
        bd.execute("UPDATE ejecuciones SET datos = '{roto'")
    with pytest.raises(ErrorPersistencia, match="dañad"):
        Repositorio(ruta).abrir_ejecucion("E001")


def test_eliminar_una_ejecucion(tmp_path, escenario_taller):
    repo = Repositorio(tmp_path / "prueba.db")
    repo.guardar_ejecucion(PlanificadorInicial().ejecutar(escenario_taller))
    repo.eliminar_ejecucion("E001")
    with pytest.raises(ErrorPersistencia, match="No existe"):
        repo.abrir_ejecucion("E001")
