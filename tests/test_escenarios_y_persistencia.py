"""RF-08 y RF-10: generación reproducible, carga validada e historial."""

import json
import sqlite3

import pytest

from motorx7.algoritmos import ParametrosGeneticos, PlanificadorGenetico, PlanificadorInicial
from motorx7.dominio import ErrorEscenario, ErrorPersistencia, ErrorValidacion, Prioridad, buscar_ciclo
from motorx7.escenarios import Tamano, caso_demostracion, generar, generar_escenario
from motorx7.persistencia import (
    Repositorio,
    asignaciones_a_csv,
    escribir_texto_escenario,
    huella_escenario,
    leer_texto_escenario,
)
from motorx7.persistencia import repositorio as modulo_repositorio


@pytest.mark.parametrize("tamano, actividades, recursos", [
    (Tamano.PEQUENO, 20, 5), (Tamano.MEDIANO, 100, 20), (Tamano.GRANDE, 500, 50)])
def test_tamanos_exactos_y_datos_variados(tamano, actividades, recursos):
    e = generar_escenario(tamano, 2026)
    assert (len(e.actividades), len(e.recursos)) == (actividades, recursos)
    assert buscar_ciclo({a.id: a.dependencias for a in e.actividades.values()}) is None
    assert any(a.dependencias for a in e.actividades.values())
    assert len({r.costo_hora for r in e.recursos.values()}) > 1
    assert len({a.prioridad for a in e.actividades.values()}) > 1
    assert {r.tipo for r in e.recursos.values()} == {q.tipo for a in e.actividades.values() for q in a.requisitos}


def test_prioridades_y_disponibilidades_variadas_en_el_mediano():
    e = generar_escenario(Tamano.MEDIANO, 2026)
    assert {a.prioridad for a in e.actividades.values()} == set(Prioridad)
    assert len({r.disponibilidad for r in e.recursos.values()}) > 1


def test_misma_semilla_mismos_datos():
    a, b, c = (generar_escenario(Tamano.MEDIANO, s) for s in (2026, 2026, 2027))
    assert escribir_texto_escenario(a) == escribir_texto_escenario(b)
    assert huella_escenario(a) != huella_escenario(c)


@pytest.mark.parametrize("argumentos", [(0, 5, 5), (5, 4, 5), (5, 5, 0)])
def test_generador_rechaza_tamanos_invalidos(argumentos):
    with pytest.raises(ErrorValidacion):
        generar(*argumentos, semilla=1)


def test_json_ida_y_vuelta():
    e = generar_escenario(Tamano.PEQUENO, 1)
    leido = leer_texto_escenario(escribir_texto_escenario(e))
    assert dict(leido.recursos) == dict(e.recursos) and dict(leido.actividades) == dict(e.actividades)
    assert (leido.semilla, leido.horizonte, leido.configuracion) == (e.semilla, e.horizonte, e.configuracion)


@pytest.mark.parametrize("cambiar, texto", [
    (lambda d: d["recursos"][0].pop("capacidad"), "capacidad"),
    (lambda d: d["recursos"][0].update(costo_hora=-1), "costo_hora"),
    (lambda d: d["recursos"].append(d["recursos"][0]), "duplicado"),
    (lambda d: d["recursos"].append(5), "estructura"),
    (lambda d: d["actividades"][0].update(dependencias=["A999"]), "A999"),
    (lambda d: d["actividades"][2].update(dependencias=["A005"]), "ciclo"),
    (lambda d: d["actividades"][0].update(fecha_limite="mañana"), "fecha inválida"),
    (lambda d: d.pop("horizonte"), "horizonte"),
    (lambda d: d.update(version=99), "versión"),
])
def test_escenario_defectuoso_no_se_carga(cambiar, texto):
    datos = json.loads(escribir_texto_escenario(caso_demostracion()))
    cambiar(datos)
    with pytest.raises(ErrorEscenario, match=texto):
        leer_texto_escenario(json.dumps(datos))


@pytest.mark.parametrize("contenido", ["{no es json", b"\xff\xfe\x00", ""])
def test_archivo_ilegible(contenido):
    with pytest.raises(ErrorPersistencia):
        leer_texto_escenario(contenido)


def test_escenario_se_guarda_y_recupera(repo):
    e = generar_escenario(Tamano.PEQUENO, 1)
    identificador = repo.guardar_escenario(e)
    assert huella_escenario(repo.abrir_escenario(identificador)) == huella_escenario(e)
    repo.eliminar_escenario(identificador)
    with pytest.raises(ErrorPersistencia, match="No existe"):
        repo.abrir_escenario(identificador)


def test_ejecucion_se_recupera_identica_tras_reabrir(tmp_path):
    ruta = tmp_path / "bd.db"
    e = generar_escenario(Tamano.PEQUENO, 2027)
    original = PlanificadorGenetico(ParametrosGeneticos(8, 4, semilla=3)).ejecutar(e)
    guardada = Repositorio(ruta).guardar_ejecucion(original)
    abierta = Repositorio(ruta).abrir_ejecucion("E001")
    assert guardada.id == "E001" and original.id is None
    for campo in ("id", "algoritmo", "parametros", "semilla", "fecha", "plan", "metricas", "informe", "evolucion"):
        assert getattr(abierta, campo) == getattr(guardada, campo), campo
    assert huella_escenario(abierta.escenario) == huella_escenario(e)


def test_historial_conserva_el_recurso_desactivado_despues(repo):
    e = caso_demostracion()
    repo.guardar_ejecucion(PlanificadorInicial().ejecutar(e))
    e.desactivar_recurso("R002")
    assert repo.abrir_ejecucion("E001").escenario.recursos["R002"].activo
    nueva = PlanificadorInicial().ejecutar(e)
    assert all("R002" not in s.recursos for s in nueva.plan.asignaciones)


def test_los_ids_no_se_reutilizan(repo):
    r = PlanificadorInicial().ejecutar(caso_demostracion())
    repo.guardar_ejecucion(r)
    repo.eliminar_ejecucion("E001")
    assert repo.guardar_ejecucion(r).id == "E002"
    assert [f.id for f in repo.listar_ejecuciones()] == ["E002"]


def test_guardado_fallido_no_deja_resultados_parciales(repo, monkeypatch):
    def fallar(_):
        raise RuntimeError("corte a mitad del guardado")
    monkeypatch.setattr(modulo_repositorio, "ejecucion_a_json", fallar)
    with pytest.raises(RuntimeError):
        repo.guardar_ejecucion(PlanificadorInicial().ejecutar(caso_demostracion()))
    assert repo.listar_ejecuciones() == []


def test_base_corrupta_da_error_controlado(tmp_path):
    ruta = tmp_path / "mala.db"
    ruta.write_bytes(b"esto no es una base de datos" * 100)
    with pytest.raises(ErrorPersistencia, match="corrupta"):
        Repositorio(ruta)


def test_contenido_alterado_se_detecta(tmp_path):
    ruta = tmp_path / "bd.db"
    repo = Repositorio(ruta)
    repo.guardar_ejecucion(PlanificadorInicial().ejecutar(caso_demostracion()))
    repo.guardar_escenario(caso_demostracion())
    bd = sqlite3.connect(ruta)
    bd.execute("UPDATE ejecuciones SET datos = replace(datos, '94000', '1')")
    bd.execute("DELETE FROM recursos WHERE id = 'R001'")
    bd.commit()
    bd.close()
    with pytest.raises(ErrorPersistencia, match="alterado"):
        repo.abrir_ejecucion("E001")
    with pytest.raises(ErrorPersistencia, match="alterado"):
        repo.abrir_escenario("S001")


def test_csv_incluye_asignadas_y_pendientes():
    r = PlanificadorInicial().ejecutar(generar_escenario(Tamano.PEQUENO, 2026))
    lineas = asignaciones_a_csv(r).splitlines()
    assert len(lineas) == 21 and sum(",pendiente," in linea for linea in lineas) == r.metricas.pendientes
