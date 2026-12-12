"""Páginas de procesos: validar, algoritmos, comparación, paralelo y análisis funcional."""

from __future__ import annotations

import pandas as pd
import streamlit as st

from motorx7.algoritmos import ParametrosGeneticos, PlanificadorGenetico, PlanificadorInicial
from motorx7.funcional import imperativas
from motorx7.funcional import transformaciones as funcional
from motorx7.funcional.metricas import comparar
from motorx7.paralelismo import comparar_modos
from motorx7.reglas import MotorReglas

from .comunes import elegir_ejecucion, exigir_escenario, mostrar_ejecucion, mostrar_informe, repositorio


# ----- Validar planificación (RF-03) -----

def pagina_validar() -> None:
    motor = MotorReglas()
    with st.expander("Ver las reglas del motor"):
        st.dataframe(pd.DataFrame([{"Código": r.codigo, "Regla": r.nombre, "Hay violación si…": r.cuando_hay_violacion}
                                   for r in motor.reglas]), hide_index=True)
    ejecucion = elegir_ejecucion("Planificación a validar", "validar")
    if ejecucion and st.button("Validar", type="primary"):
        # Solo revisa el plan: no lo cambia.
        mostrar_informe(motor.validar(ejecucion.escenario, ejecucion.plan))


# ----- Algoritmo inicial (RF-04) -----

def pagina_inicial() -> None:
    escenario = exigir_escenario()
    st.write(f"Escenario: **{escenario.nombre}**")
    st.write("Criterio de orden: prioridad; si empatan, fecha límite; si empatan, ID.")
    if st.button("Ejecutar", type="primary"):
        with st.spinner("Planificando…"):
            ejecucion = repositorio().guardar_ejecucion(PlanificadorInicial().ejecutar(escenario))
        st.success(f"Terminó. Ejecución guardada como {ejecucion.id}")
        mostrar_ejecucion(ejecucion)


# ----- Algoritmo genético (RF-05) -----

def pagina_genetico() -> None:
    escenario = exigir_escenario()
    st.write(f"Escenario: **{escenario.nombre}**")
    base = ParametrosGeneticos()
    c1, c2, c3 = st.columns(3)
    poblacion = c1.number_input("Población", value=base.poblacion, step=1)
    generaciones = c1.number_input("Generaciones máximas", value=base.generaciones, step=1)
    cruce = c2.number_input("Probabilidad de cruzamiento", value=base.prob_cruce, step=0.05)
    mutacion = c2.number_input("Probabilidad de mutación", value=base.prob_mutacion, step=0.05)
    elitismo = c3.number_input("Elitismo", value=base.elitismo, step=1)
    semilla = c3.number_input("Semilla", value=base.semilla, step=1)
    if st.button("Ejecutar optimización", type="primary"):
        parametros = ParametrosGeneticos(int(poblacion), int(generaciones), cruce, mutacion, int(elitismo), int(semilla))
        with st.spinner("Optimizando… puede tardar en escenarios grandes"):
            ejecucion = repositorio().guardar_ejecucion(PlanificadorGenetico(parametros).ejecutar(escenario))
        st.success(f"Terminó. Ejecución guardada como {ejecucion.id}")
        mostrar_ejecucion(ejecucion)


# ----- Comparación (RF-09) -----

def pagina_comparacion() -> None:
    primera = elegir_ejecucion("Primera ejecución (por ejemplo, el algoritmo inicial)", "primera")
    segunda = elegir_ejecucion("Segunda ejecución (por ejemplo, el genético)", "segunda")
    if primera and segunda and st.button("Comparar", type="primary"):
        filas, conclusion = comparar(primera, segunda)
        if filas:
            st.dataframe(pd.DataFrame([{
                "Métrica": f.metrica, primera.algoritmo: round(f.primera, 4), segunda.algoritmo: round(f.segunda, 4),
                "Diferencia": round(f.diferencia, 4),
                "%": "—" if f.porcentaje is None else f"{f.porcentaje:+.1f} %", "Resultado": f.resultado}
                for f in filas]), hide_index=True)
            st.write("Violaciones por regla: " + str(primera.informe.violaciones_por_regla() or "ninguna") +
                     " / " + str(segunda.informe.violaciones_por_regla() or "ninguna"))
        st.info(conclusion)


# ----- Secuencial y paralelo (RF-07) -----

def pagina_paralelo() -> None:
    escenario = exigir_escenario()
    st.write(f"Escenario: **{escenario.nombre}**")
    c1, c2, c3 = st.columns(3)
    evaluaciones = c1.number_input("Evaluaciones", min_value=1, value=100, step=10)
    procesos = c2.number_input("Procesos", min_value=1, max_value=16, value=4, step=1)
    semilla = c3.number_input("Semilla", value=2026, step=1)
    if st.button("Comparar", type="primary"):
        with st.spinner("Ejecutando las dos versiones…"):
            r = comparar_modos(escenario, int(evaluaciones), int(procesos), int(semilla))
        c1, c2, c3 = st.columns(3)
        c1.metric("Secuencial", f"{r.secuencial.segundos:.2f} s")
        c2.metric(f"Paralelo ({r.paralelo.procesos} procesos)", f"{r.paralelo.segundos:.2f} s")
        c3.metric("Aceleración", f"{r.aceleracion:.2f}×")
        st.write(f"Evaluaciones: {evaluaciones} · Fallos: {r.secuencial.fallos} secuencial, {r.paralelo.fallos} paralelo")
        st.write("Resultados equivalentes: " + ("sí" if r.equivalentes else "NO"))
        st.info(r.observacion)


# ----- Análisis funcional (RF-06) -----

def pagina_funcional() -> None:
    fuente = st.radio("Analizar", ["Escenario activo", "Una ejecución guardada"], horizontal=True)
    if fuente == "Escenario activo":
        escenario, plan = exigir_escenario(), None
    else:
        ejecucion = elegir_ejecucion("Ejecución", "funcional")
        if not ejecucion:
            return
        escenario, plan = ejecucion.escenario, ejecucion.plan

    st.subheader("Métricas")
    st.write(f"Recursos activos: {len(funcional.recursos_activos(escenario.recursos()))}")
    st.write("Actividades por prioridad: " +
             ", ".join(f"{k}: {len(v)}" for k, v in funcional.actividades_por_prioridad(escenario.actividades()).items()))
    if plan:
        st.write("Costo por recurso (₡)")
        st.dataframe(pd.DataFrame(list(funcional.costo_por_recurso(escenario, plan).items()),
                                  columns=["Recurso", "Costo"]), hide_index=True)
        st.write("Tareas retrasadas")
        st.dataframe(pd.DataFrame(funcional.tareas_retrasadas(escenario, plan), columns=["Actividad", "Minutos"]),
                     hide_index=True)
        st.write(f"Utilización: {funcional.utilizacion(escenario, plan):.0%}")

    st.subheader("Funcional contra imperativo")
    costos = [r.costo_hora for r in escenario.recursos()]
    pruebas = [
        ("Filtrar recursos activos", funcional.recursos_activos, imperativas.recursos_activos, escenario.recursos()),
        ("Calcular costo total", funcional.costo_total, imperativas.costo_total, costos),
        ("Agrupar actividades por prioridad", funcional.actividades_por_prioridad,
         imperativas.actividades_por_prioridad, escenario.actividades()),
    ]
    st.dataframe(pd.DataFrame([{"Operación": nombre, "Mismo resultado": "sí" if f(datos) == i(datos) else "NO"}
                               for nombre, f, i, datos in pruebas]), hide_index=True)
