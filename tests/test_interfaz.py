"""RF-11: la secuencia demostrativa completa sobre la interfaz real, sin navegador."""

import ast
from pathlib import Path

import pytest
from conftest import plan, tramo
from streamlit.testing.v1 import AppTest

from motorx7.dominio import ErrorValidacion, Requisito
from motorx7.interfaz import formularios
from motorx7.interfaz.comunes import asignar_carriles
from motorx7.interfaz.principal import PAGINAS

RAIZ = Path(__file__).resolve().parents[1]


@pytest.fixture
def app(tmp_path, monkeypatch):
    monkeypatch.setenv("MOTORX7_BD", str(tmp_path / "ui.db"))
    return AppTest.from_file(str(RAIZ / "app.py"), default_timeout=90).run()


def ir(app, pagina):
    app.sidebar.radio(key="pagina").set_value(pagina).run()
    assert not app.exception, app.exception
    return app


def pulsar(app, clave):
    app.button(key=clave).click().run()
    assert not app.exception, app.exception
    return app


def textos(elementos):
    return " ".join(str(e.value) for e in elementos)


def test_todas_las_paginas_abren_sin_datos(app):
    for pagina in PAGINAS:
        ir(app, pagina)
    ir(app, "Optimización genética")
    assert "Debe cargar o generar un escenario" in textos(app.warning)


def test_secuencia_demostrativa(app):
    pulsar(app, "demo")
    pulsar(app, "guardar_escenario")
    assert "S001" in textos(app.success)
    ir(app, "Recursos")
    ir(app, "Actividades")
    pulsar(ir(app, "Algoritmo inicial"), "ejecutar_inicial")
    assert "E001" in textos(app.success)
    pulsar(ir(app, "Validar planificación"), "validar")
    assert "Estado global: FACTIBLE" in textos(app.success)

    ir(app, "Optimización genética")
    app.number_input(key="g_generaciones").set_value(5)
    pulsar(app, "ejecutar_genetico")
    assert "E002" in textos(app.success) and "baja 120 min" in textos(app.info)

    pulsar(ir(app, "Comparación de resultados"), "comparar")
    assert "mejoró" in textos(app.info)

    ir(app, "Secuencial y paralelo")
    app.number_input(key="p_numero").set_value(4)
    app.number_input(key="p_procesos").set_value(2)
    pulsar(app, "p_comparar")
    assert "Sí" in textos(app.metric)

    ir(app, "Análisis funcional")
    pulsar(ir(app, "Historial y persistencia"), "repetir")
    assert "el plan es idéntico" in textos(app.success)


def test_errores_de_validacion_se_muestran_sin_mensaje_de_exito(app):
    pulsar(app, "demo")
    ir(app, "Optimización genética")
    app.number_input(key="g_poblacion").set_value(1)
    pulsar(app, "ejecutar_genetico")
    assert "poblacion" in textos(app.error) and not app.success


def test_registrar_recurso_duplicado_y_luego_valido(app):
    pulsar(app, "demo")
    ir(app, "Recursos")
    app.radio(key="accion_recurso").set_value("Nuevo").run()
    for clave, valor in (("rid_Nuevo_", "R001"), ("rnombre_Nuevo_", "Nuevo mecánico"), ("rhab_Nuevo_", "frenos")):
        app.text_input(key=clave).set_value(valor)
    app.button[0].click().run()
    assert "ID duplicado" in textos(app.error)
    app.text_input(key="rid_Nuevo_").set_value("R100")
    app.button[0].click().run()
    assert "R100 guardado" in textos(app.success)
    assert "R100" in app.session_state["escenario"].recursos


def test_comparar_escenarios_distintos_advierte(app):
    pulsar(app, "demo")
    pulsar(ir(app, "Algoritmo inicial"), "ejecutar_inicial")
    pulsar(ir(app, "Escenarios"), "generar")
    pulsar(ir(app, "Algoritmo inicial"), "ejecutar_inicial")
    pulsar(ir(app, "Comparación de resultados"), "comparar")
    assert "no es válida" in textos(app.error)


def test_formularios_ida_y_vuelta_y_errores():
    intervalos = (tramo(8, 12), tramo(13, 17))
    requisitos = (Requisito("unidad operativa", {"inspección"}, 2),)
    assert formularios.leer_disponibilidad(formularios.escribir_disponibilidad(intervalos)) == intervalos
    assert formularios.leer_requisitos(formularios.escribir_requisitos(requisitos)) == requisitos
    for funcion, texto in ((formularios.leer_disponibilidad, "8 a 12"), (formularios.leer_disponibilidad, "nada"),
                           (formularios.leer_requisitos, "humano frenos 1"),
                           (formularios.leer_requisitos, "humano | frenos | dos")):
        with pytest.raises(ErrorValidacion):
            funcion(texto)


def test_cronograma_separa_los_usos_simultaneos():
    usos = plan(("A1", "R", 8, 11), ("A2", "R", 8, 10), ("A3", "R", 10, 12)).asignaciones
    assert {s.actividad_id: c for s, c in asignar_carriles(usos)} == {"A2": 0, "A1": 1, "A3": 0}


def test_dependencias_entre_capas():
    """La arquitectura documentada se comprueba leyendo los import de cada módulo."""
    permitidas = {"dominio": set(), "reglas": {"dominio"}, "funcional": {"dominio"}, "escenarios": {"dominio"},
                  "algoritmos": {"dominio", "reglas", "funcional"}, "persistencia": {"dominio"},
                  "paralelismo": {"dominio", "algoritmos", "persistencia"}}
    for capa, admite in permitidas.items():
        for archivo in (RAIZ / "motorx7" / capa).glob("*.py"):
            for nodo in ast.walk(ast.parse(archivo.read_text(encoding="utf-8"))):
                nombres = ([nodo.module or ""] if isinstance(nodo, ast.ImportFrom) and not nodo.level
                           else [a.name for a in nodo.names] if isinstance(nodo, ast.Import) else [])
                for nombre in nombres:
                    assert not nombre.startswith("streamlit"), archivo
                    if nombre.startswith("motorx7."):
                        assert nombre.split(".")[1] in admite | {capa}, f"{archivo} importa {nombre}"
