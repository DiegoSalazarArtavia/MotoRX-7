"""Páginas de procesos: validación, algoritmos, análisis funcional, paralelismo y comparación."""

from __future__ import annotations

import os

import pandas as pd
import streamlit as st

from motorx7.algoritmos import Criterio, ParametrosGeneticos, PlanificadorGenetico, PlanificadorInicial
from motorx7.dominio import Asignacion, Escenario, Intervalo, Planificacion
from motorx7.funcional import imperativas, transformaciones as fn
from motorx7.funcional.metricas import comparar
from motorx7.paralelismo import (
    ComparacionParalela,
    EvaluarCromosoma,
    Medicion,
    ReplicaGenetica,
    ejecutar_paralelo,
    ejecutar_secuencial,
)
from motorx7.persistencia import huella_escenario
from motorx7.reglas import MotorReglas

from .comunes import (
    elegir_ejecucion,
    exigir_escenario,
    mostrar_ejecucion,
    mostrar_informe,
    repositorio,
    tabla,
)
from .formularios import leer_lista


def pagina_validar() -> None:
    motor = MotorReglas()
    with st.expander("Reglas del motor"):
        tabla([{"Código": r.codigo, "Regla": r.nombre, "Lectura lógica": r.clausula} for r in motor.reglas])
    ejecucion = elegir_ejecucion("Planificación", "plan_validar")
    st.caption("Puede modificar la tabla para probar un conflicto. La validación no cambia el plan guardado.")
    editada = st.data_editor(
        pd.DataFrame([{"Actividad": s.actividad_id, "Recursos": ", ".join(s.recursos), "Inicio": s.inicio,
                       "Fin": s.fin} for s in ejecucion.plan.asignaciones]),
        hide_index=True, num_rows="dynamic", key=f"editor_{ejecucion.id}")
    contra_actual = st.checkbox("Validar contra el escenario activo en lugar del guardado con la ejecución",
                                key="contra_actual")
    escenario = exigir_escenario() if contra_actual else ejecucion.escenario
    if st.button("Validar", type="primary", key="validar"):
        filas = editada.dropna()
        if len(filas) < len(editada):
            st.warning("Se ignoraron filas incompletas.")
        plan = Planificacion(tuple(
            Asignacion(str(f["Actividad"]).strip(), tuple(leer_lista(f["Recursos"])),
                       Intervalo(pd.Timestamp(f["Inicio"]).to_pydatetime(), pd.Timestamp(f["Fin"]).to_pydatetime()))
            for f in filas.to_dict("records")), ejecucion.plan.pendientes)
        mostrar_informe(motor.validar(escenario, plan))


def pagina_inicial() -> None:
    escenario = exigir_escenario()
    st.caption(f"Escenario: {escenario.nombre}")
    criterio = st.selectbox("Criterio de ordenamiento", list(Criterio), key="criterio")
    if st.button("Ejecutar", type="primary", key="ejecutar_inicial"):
        with st.spinner("Planificando…"):
            ejecucion = repositorio().guardar_ejecucion(PlanificadorInicial(criterio).ejecutar(escenario))
        st.session_state["ultima_inicial"] = ejecucion
        st.success(f"Ejecución {ejecucion.id} terminada y guardada")
    if ejecucion := st.session_state.get("ultima_inicial"):
        mostrar_ejecucion(ejecucion)


def pagina_genetico() -> None:
    escenario = exigir_escenario()
    st.caption(f"Escenario: {escenario.nombre}")
    base = ParametrosGeneticos()
    c1, c2, c3 = st.columns(3)
    poblacion = c1.number_input("Población", value=base.poblacion, step=1, key="g_poblacion")
    generaciones = c1.number_input("Generaciones máximas", value=base.generaciones, step=1, key="g_generaciones")
    cruzamiento = c2.number_input("Probabilidad de cruzamiento", value=base.prob_cruzamiento, step=0.05, key="g_cruce")
    mutacion = c2.number_input("Probabilidad de mutación", value=base.prob_mutacion, step=0.05, key="g_mutacion")
    elitismo = c3.number_input("Elitismo", value=base.elitismo, step=1, key="g_elitismo")
    semilla = c3.number_input("Semilla", value=base.semilla, step=1, key="g_semilla")
    paciencia = c1.number_input("Parar tras N generaciones sin mejora (0 = nunca)", value=base.paciencia, step=1,
                                key="g_paciencia")
    torneo = c2.number_input("Tamaño del torneo", value=base.torneo, step=1, key="g_torneo")
    sembrar = c3.checkbox("Incluir la solución inicial en la población", base.sembrar_inicial, key="g_sembrar")
    if st.button("Ejecutar optimización", type="primary", key="ejecutar_genetico"):
        parametros = ParametrosGeneticos(int(poblacion), int(generaciones), cruzamiento, mutacion, int(elitismo),
                                         int(torneo), int(paciencia), sembrar, int(semilla))
        barra = st.progress(0.0, "Evaluando la población inicial…")
        ejecucion = PlanificadorGenetico(parametros).ejecutar(
            escenario, lambda n, total, mejor: barra.progress(n / total, f"Generación {n}/{total} · aptitud {mejor:.4f}"))
        barra.empty()
        inicial = PlanificadorInicial().ejecutar(escenario)
        ejecucion = repositorio().guardar_ejecucion(ejecucion)
        st.session_state["ultima_genetica"] = ejecucion, comparar(inicial, ejecucion, True).conclusion
        st.success(f"Ejecución {ejecucion.id} terminada y guardada")
    if guardada := st.session_state.get("ultima_genetica"):
        ejecucion, conclusion = guardada
        st.info(f"Frente al algoritmo inicial. {conclusion}")
        mostrar_ejecucion(ejecucion)


def pagina_funcional() -> None:
    ejecucion = elegir_ejecucion("Ejecución", "ejecucion_funcional")
    escenario, asignaciones = ejecucion.escenario, ejecucion.plan.asignaciones
    metrica = st.selectbox("Métrica", ["Recursos activos", "Actividades por prioridad", "Costo por recurso",
                                       "Tareas retrasadas", "Utilización"], key="metrica")
    if metrica == "Recursos activos":
        tabla([{"ID": r.id, "Nombre": r.nombre, "Tipo": str(r.tipo)}
               for r in fn.filtrar_activos(escenario.recursos.values())])
    elif metrica == "Actividades por prioridad":
        tabla([{"Prioridad": str(p), "Cantidad": len(ids), "Actividades": ", ".join(ids)}
               for p, ids in fn.agrupar_por_prioridad(escenario.actividades.values()).items()])
    elif metrica == "Costo por recurso":
        st.bar_chart(pd.Series(fn.costo_por_recurso(escenario.recursos, asignaciones), name="Costo (₡)"))
    elif metrica == "Tareas retrasadas":
        tabla([{"Actividad": a, "Retraso (min)": m}
               for a, m in fn.tareas_retrasadas(escenario.actividades, asignaciones)])
    else:
        st.bar_chart(pd.Series(fn.utilizacion_por_recurso(escenario, asignaciones), name="Utilización") * 100)

    st.subheader("Funcional frente a imperativo")
    costos = tuple(map(fn.costo_asignacion(escenario.recursos), asignaciones))
    recursos, actividades = tuple(escenario.recursos.values()), tuple(escenario.actividades.values())
    operaciones = (("Filtrar recursos activos", fn.filtrar_activos, imperativas.filtrar_activos, recursos, len),
                   ("Sumar costos", fn.sumar_costos, imperativas.sumar_costos, costos, lambda v: f"₡{v:,.0f}"),
                   ("Agrupar por prioridad", fn.agrupar_por_prioridad, imperativas.agrupar_por_prioridad, actividades,
                    lambda v: ", ".join(f"{p}: {len(ids)}" for p, ids in v.items())))
    tabla([{"Operación": nombre, "Funcional": str(ver(funcional(datos))), "Imperativa": str(ver(imperativa(datos))),
            "Equivalentes": "sí" if funcional(datos) == imperativa(datos) else "NO"}
           for nombre, funcional, imperativa, datos, ver in operaciones])


def pagina_paralelo() -> None:
    escenario = exigir_escenario()
    st.caption(f"Escenario: {escenario.nombre}")
    tareas = {"Evaluar cromosomas (grano fino)": EvaluarCromosoma(),
              "Réplicas del genético (grano grueso)": ReplicaGenetica()}
    c1, c2 = st.columns(2)
    nombre = c1.selectbox("Tipo de evaluación", list(tareas), key="p_tarea")
    evaluaciones = int(c1.number_input("Evaluaciones independientes", value=200, min_value=1, step=10, key="p_numero"))
    nucleos = os.cpu_count() or 1
    procesos = int(c2.number_input("Procesos", value=min(4, nucleos), min_value=1, max_value=61, step=1, key="p_procesos"))
    semilla = int(c2.number_input("Semilla", value=2026, step=1, key="p_semilla"))
    st.caption(f"Este equipo tiene {nucleos} procesadores lógicos.")

    # Las mediciones solo se comparan si corresponden exactamente a la misma carga.
    carga = (huella_escenario(escenario), nombre, evaluaciones, semilla)
    guardado = st.session_state.get("medicion")
    if not guardado or guardado["carga"] != carga:
        guardado = {"carga": carga}
    b1, b2, b3 = st.columns(3)
    secuencial = b1.button("Ejecutar secuencial", key="p_secuencial")
    paralelo = b2.button("Ejecutar paralelo", key="p_paralelo")
    ambos = b3.button("Comparar", type="primary", key="p_comparar")
    if secuencial or ambos:
        guardado["secuencial"] = _medir("Secuencial", escenario, evaluaciones, semilla, tareas[nombre], None)
    if paralelo or ambos:
        guardado["paralelo"] = _medir("Paralelo", escenario, evaluaciones, semilla, tareas[nombre], procesos)
    st.session_state["medicion"] = guardado

    mediciones: list[Medicion] = [guardado[k] for k in ("secuencial", "paralelo") if k in guardado]
    if not mediciones:
        return
    tabla([{"Modo": m.modo, "Procesos": m.procesos, "Evaluaciones": len(m.resultados), "Tiempo (s)": round(m.tiempo_s, 3),
            "Fallos": m.fallos} for m in mediciones])
    for m in mediciones:
        if m.fallos:
            st.error(f"{m.modo}: " + "; ".join(sorted({r.error for r in m.resultados if r.error})))
    if len(mediciones) == 2:
        comparacion = ComparacionParalela(*mediciones)
        c1, c2 = st.columns(2)
        c1.metric("Aceleración (secuencial / paralelo)", f"{comparacion.aceleracion:.2f}×")
        c2.metric("Resultados equivalentes", "Sí" if comparacion.equivalentes else "NO")
        st.info(comparacion.observacion)


def _medir(modo: str, escenario: Escenario, evaluaciones: int, semilla: int, tarea, procesos: int | None) -> Medicion:
    # Sin barra de avance: actualizar la pantalla durante la medición alteraría el tiempo.
    with st.spinner(f"{modo}: procesando {evaluaciones} evaluaciones…"):
        if procesos is None:
            return ejecutar_secuencial(escenario, evaluaciones, semilla, tarea)
        return ejecutar_paralelo(escenario, evaluaciones, semilla, tarea, procesos)


def pagina_comparacion() -> None:
    # El historial va de la más reciente a la más antigua: por defecto, penúltima contra última.
    primera = elegir_ejecucion("Primera ejecución (referencia)", "comparar_1", 1)
    segunda = elegir_ejecucion("Segunda ejecución", "comparar_2", 0)
    if not st.button("Comparar", type="primary", key="comparar"):
        return
    resultado = comparar(primera, segunda, huella_escenario(primera.escenario) == huella_escenario(segunda.escenario))
    for advertencia in resultado.advertencias:
        st.error(advertencia)
    if not resultado.valida:
        return
    st.info(resultado.conclusion)
    tabla([{"Métrica": f.metrica, f"{primera.id} {primera.algoritmo}": round(f.primera, 4),
            f"{segunda.id} {segunda.algoritmo} ": round(f.segunda, 4), "Diferencia": round(f.diferencia, 4),
            "Diferencia (%)": "no aplica" if f.porcentaje is None else f"{f.porcentaje:+.1f} %", "Efecto": f.efecto}
           for f in resultado.filas])
    tabla([{"Ejecución": e.id, "Factibilidad": e.informe.estado,
            "Violaciones por tipo": ", ".join(f"{r}: {n}" for r, n in e.metricas.violaciones.items()) or "ninguna"}
           for e in (primera, segunda)])
