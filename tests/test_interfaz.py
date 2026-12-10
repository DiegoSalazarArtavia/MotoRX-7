"""RF-11: la secuencia demostrativa completa sobre la interfaz real, sin navegador."""

import ast
from datetime import date
from pathlib import Path

import pytest
from conftest import actividad, escenario, hora, plan, recurso, tramo
from streamlit.testing.v1 import AppTest

from motorx7.dominio import ErrorValidacion, Requisito, TipoRecurso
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


def campo(elementos, prefijo):
    return next(e for e in elementos if e.key and e.key.startswith(prefijo))


def test_registrar_recurso_duplicado_y_luego_valido(app):
    pulsar(app, "demo")
    ir(app, "Recursos")
    app.radio(key="accion_recurso").set_value("Nuevo").run()
    assert campo(app.text_input, "r_id_").value == "R008"
    campo(app.text_input, "r_id_").set_value("R001")
    campo(app.text_input, "r_nombre_").set_value("Nuevo mecánico")
    campo(app.multiselect, "r_hab_").set_value(["frenos"])
    pulsar(app, "guardar_recurso")
    assert "ID duplicado" in textos(app.error) and not app.success
    campo(app.text_input, "r_id_").set_value("R100")
    pulsar(app, "guardar_recurso")
    assert "R100 guardado" in textos(app.success)
    assert "R100" in app.session_state["escenario"].recursos
    assert campo(app.text_input, "r_nombre_").value == ""  # el formulario queda limpio


def test_crear_un_taller_desde_cero_sin_escribir_formatos(app):
    ir(app, "Escenarios")
    app.date_input(key="nuevo_inicio").set_value(date(2027, 1, 11))
    pulsar(app, "crear_vacio")
    ir(app, "Recursos")
    campo(app.text_input, "r_nombre_").set_value("Ana")
    campo(app.multiselect, "r_hab_").set_value(["frenos"])
    campo(app.selectbox, "r_horario_").set_value(formularios.Horario.MANANAS)
    pulsar(app, "guardar_recurso")
    ir(app, "Actividades")
    campo(app.text_input, "a_desc_").set_value("Frenos")
    campo(app.multiselect, "a_hab_0_").set_value(["frenos"])
    campo(app.number_input, "a_horas_").set_value(2)
    pulsar(app, "guardar_actividad")
    assert "A001 guardada" in textos(app.success) and "Atención" not in textos(app.success)
    pulsar(ir(app, "Algoritmo inicial"), "ejecutar_inicial")
    asignacion, = app.session_state["ultima_inicial"].plan.asignaciones
    assert asignacion.recursos == ("R001",) and asignacion.intervalo == tramo(8, 10)


def test_editar_sin_cambios_conserva_recursos_y_actividades(app):
    pulsar(app, "demo")
    antes = app.session_state["escenario"].copia()
    for pagina, accion, selector, boton, ids in (
            ("Recursos", "accion_recurso", "recurso", "guardar_recurso", antes.recursos),
            ("Actividades", "accion_actividad", "actividad", "guardar_actividad", antes.actividades)):
        ir(app, pagina)
        app.radio(key=accion).set_value("Editar").run()
        for identificador in ids:
            app.selectbox(key=selector).set_value(identificador).run()
            pulsar(app, boton)
            assert f"{identificador} guardad" in textos(app.success)
    despues = app.session_state["escenario"]
    assert dict(despues.recursos) == dict(antes.recursos)
    assert dict(despues.actividades) == dict(antes.actividades)


def test_ciclo_elegido_en_la_lista_se_rechaza(app):
    pulsar(app, "demo")
    ir(app, "Actividades")
    app.radio(key="accion_actividad").set_value("Editar").run()
    app.selectbox(key="actividad").set_value("A003").run()
    campo(app.multiselect, "a_dep_").set_value(["A005"])
    pulsar(app, "guardar_actividad")
    assert "ciclo" in textos(app.error) and not app.session_state["escenario"].actividades["A003"].dependencias


def test_inicio_lleva_a_cada_paso(app):
    pulsar(app, "demo")
    pulsar(app, "ir_3")
    assert app.session_state["pagina"] == "Algoritmo inicial"


def test_comparar_escenarios_distintos_advierte(app):
    pulsar(app, "demo")
    pulsar(ir(app, "Algoritmo inicial"), "ejecutar_inicial")
    pulsar(ir(app, "Escenarios"), "generar")
    pulsar(ir(app, "Algoritmo inicial"), "ejecutar_inicial")
    pulsar(ir(app, "Comparación de resultados"), "comparar")
    assert "no es válida" in textos(app.error)


def test_horarios_predefinidos():
    semana = formularios.horizonte_semanal(date(2027, 1, 15), 2)  # viernes y lunes
    assert (semana.inicio, semana.fin) == (hora(8, dia=15), hora(17, dia=18))
    assert formularios.intervalos_de(formularios.Horario.MANANAS, semana) == (tramo(8, 12, 15), tramo(8, 12, 18))
    for horario in formularios.Horario:
        if horario is not formularios.Horario.PERSONALIZADO:
            assert formularios.horario_de(formularios.intervalos_de(horario, semana), semana) is horario
    assert formularios.horario_de([tramo(9, 10, 15)], semana) is formularios.Horario.PERSONALIZADO


def test_tabla_de_intervalos_ida_y_vuelta_y_fila_incompleta():
    filas = formularios.tabla_de_intervalos([tramo(8, 12), tramo(13, 17)]).to_dict("records")
    assert [formularios.intervalo_de_fila(f) for f in filas] == [tramo(8, 12), tramo(13, 17)]
    with pytest.raises(ErrorValidacion, match="sin inicio o sin fin"):
        formularios.intervalo_de_fila({"Inicio": hora(8), "Fin": None})


def test_sugerencias_de_los_formularios():
    assert formularios.siguiente_id("R", []) == "R001"
    assert formularios.siguiente_id("R", ["R002", "R010", "Rx", "A050"]) == "R011"
    e = escenario([recurso(habilidades=("soldadura",)), recurso("R002", activo=False)], [actividad()])
    assert "soldadura" in formularios.habilidades_conocidas(e, TipoRecurso.HUMANO)
    assert "soldadura" not in formularios.habilidades_conocidas(e, TipoRecurso.EQUIPO)
    requisito = Requisito(TipoRecurso.HUMANO, {"frenos"})
    assert formularios.requisitos_sin_recurso(e, [requisito]) == [requisito]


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
