"""Páginas de datos: Escenarios, Recursos, Actividades e Historial."""

from __future__ import annotations

from datetime import datetime, timedelta

import pandas as pd
import streamlit as st

from motorx7.algoritmos import ParametrosGeneticos, PlanificadorGenetico, PlanificadorInicial
from motorx7.dominio import (
    Actividad,
    EstadoActividad,
    Intervalo,
    Prioridad,
    Requisito,
    TipoRecurso,
    crear_recurso,
)
from motorx7.escenarios import Tamano, generar_escenario
from motorx7.escenarios.generador import MANANA, TARDE
from motorx7.persistencia import asignaciones_csv, exportar_ejecucion, exportar_escenario, importar_escenario

from .comunes import escenario_activo, exigir_escenario, mostrar_ejecucion, repositorio, usar_escenario

HORARIOS = ["Lunes a viernes, 8 a 12 y 1 a 5", "Solo mañanas (8 a 12)", "Solo tardes (1 a 5)", "Personalizado"]


# ----- Escenarios (RF-08) -----

def pagina_escenarios() -> None:
    st.subheader("Generar")
    c1, c2 = st.columns(2)
    nombres = {"Pequeño (20/5)": Tamano.PEQUENO, "Mediano (100/20)": Tamano.MEDIANO, "Grande (500/50)": Tamano.GRANDE}
    tamano = c1.selectbox("Tamaño", list(nombres))
    semilla = c2.number_input("Semilla", value=2026, step=1)
    if st.button("Generar", type="primary"):
        usar_escenario(generar_escenario(nombres[tamano], int(semilla)))
        st.success("Escenario generado")

    st.subheader("Cargar")
    archivo = st.file_uploader("Archivo JSON de un escenario", type="json")
    if archivo and st.button("Cargar archivo"):
        usar_escenario(importar_escenario(archivo.getvalue()))
        st.success("Escenario cargado")
    guardados = {f"{f[0]} · {f[1]} · {f[2]}": f[0] for f in repositorio().listar_escenarios()}
    if guardados:
        elegido = st.selectbox("O abrir uno guardado", list(guardados))
        if st.button("Abrir guardado"):
            usar_escenario(repositorio().abrir_escenario(guardados[elegido]))
            st.success("Escenario abierto")

    escenario = escenario_activo()
    if escenario is None:
        st.info("Todavía no hay un escenario activo. Genere uno o cárguelo.")
        return
    st.subheader(f"Escenario activo: {escenario.nombre}")
    c1, c2 = st.columns(2)
    if c1.button("Guardar en la base de datos"):
        st.success(f"Escenario guardado con ID {repositorio().guardar_escenario(escenario)}")
    c2.download_button("Exportar a JSON", exportar_escenario(escenario), "escenario.json")

    st.write("**Resumen**")
    actividades = escenario.actividades()
    prioridades = {p.value: sum(1 for a in actividades if a.prioridad == p) for p in Prioridad}
    st.write(f"Recursos: {len(escenario.recursos())} · Actividades: {len(actividades)} · "
             f"Con dependencias: {sum(1 for a in actividades if a.dependencias)} · Semilla: {escenario.semilla}")
    st.write("Actividades por prioridad: " + ", ".join(f"{k}: {v}" for k, v in prioridades.items()))


# ----- Recursos (RF-01) -----

def pagina_recursos() -> None:
    escenario = exigir_escenario()
    st.dataframe(pd.DataFrame([{
        "ID": r.id, "Nombre": r.nombre, "Tipo": r.tipo.value, "Habilidades": ", ".join(sorted(r.habilidades)),
        "Capacidad": r.capacidad, "Costo/hora": r.costo_hora,
        "Disponibilidad": f"{len(r.disponibilidad)} turnos", "Estado": "activo" if r.activo else "inactivo"}
        for r in escenario.recursos()]), hide_index=True)

    ids = [r.id for r in escenario.recursos()]
    accion = st.radio("Acción", ["Consultar", "Nuevo", "Editar", "Desactivar"], horizontal=True)
    if accion == "Nuevo":
        _formulario_recurso(escenario, None)
    elif ids:
        recurso = escenario.recurso(st.selectbox("Recurso", ids))
        if accion == "Consultar":
            st.write(recurso.describir())
            st.write("Disponibilidad: " + ", ".join(str(i) for i in recurso.disponibilidad))
        elif accion == "Editar":
            _formulario_recurso(escenario, recurso)
        elif st.button("Desactivar"):
            escenario.desactivar_recurso(recurso.id)
            st.success(f"{recurso.id} desactivado. Las ejecuciones guardadas no cambian.")


def _formulario_recurso(escenario, actual) -> None:
    with st.form("recurso"):
        id = st.text_input("ID", actual.id if actual else "", disabled=actual is not None)
        nombre = st.text_input("Nombre", actual.nombre if actual else "")
        tipos = list(TipoRecurso)
        tipo = st.selectbox("Tipo", tipos, format_func=lambda t: t.value,
                            index=tipos.index(actual.tipo) if actual else 0)
        capacidad = st.number_input("Capacidad", min_value=1, value=actual.capacidad if actual else 1, step=1)
        costo = st.number_input("Costo por hora (₡)", min_value=0.0, value=actual.costo_hora if actual else 5000.0)
        habilidades = st.text_input("Habilidades (separadas por coma)",
                                    ", ".join(sorted(actual.habilidades)) if actual else "")
        horario = st.selectbox("Horario", HORARIOS)
        tabla = st.data_editor(pd.DataFrame(
            [{"Inicio": i.inicio, "Fin": i.fin} for i in (actual.disponibilidad if actual else [])],
            columns=["Inicio", "Fin"]), num_rows="dynamic", key="tabla_horario")
        st.caption("La tabla solo se usa si elige «Personalizado».")
        if st.form_submit_button("Guardar recurso", type="primary"):
            if horario == "Personalizado":
                disponibilidad = [Intervalo(pd.Timestamp(f["Inicio"]).to_pydatetime(),
                                            pd.Timestamp(f["Fin"]).to_pydatetime())
                                  for f in tabla.dropna().to_dict("records")]
            else:
                disponibilidad = _horario_predefinido(escenario.horizonte, HORARIOS.index(horario))
            recurso = crear_recurso(tipo, id=actual.id if actual else id, nombre=nombre, capacidad=int(capacidad),
                                    costo_hora=costo, habilidades=set(habilidades.split(",")),
                                    disponibilidad=disponibilidad, activo=actual.activo if actual else True)
            if actual:
                escenario.editar_recurso(recurso)
            else:
                escenario.agregar_recurso(recurso)
            st.success(f"Recurso {recurso.id} guardado")


def _horario_predefinido(horizonte: Intervalo, opcion: int) -> list[Intervalo]:
    turnos = [(MANANA, TARDE), (MANANA,), (TARDE,)][opcion]
    dias = []
    dia = horizonte.inicio.date()
    while dia <= horizonte.fin.date():
        if dia.weekday() < 5:
            dias.append(dia)
        dia += timedelta(days=1)
    return [Intervalo(datetime.combine(d, t[0]), datetime.combine(d, t[1])) for d in dias for t in turnos]


# ----- Actividades (RF-02) -----

def pagina_actividades() -> None:
    escenario = exigir_escenario()
    st.dataframe(pd.DataFrame([{
        "ID": a.id, "Descripción": a.descripcion, "Duración (min)": a.duracion, "Prioridad": a.prioridad.value,
        "Ventana": f"{a.inicio_permitido:%d/%m %H:%M} a {a.fecha_limite:%d/%m %H:%M}",
        "Recursos": "; ".join(str(q) for q in a.requisitos), "Dependencias": ", ".join(sorted(a.dependencias)),
        "Estado": a.estado.value} for a in escenario.actividades()]), hide_index=True)

    ids = [a.id for a in escenario.actividades()]
    accion = st.radio("Acción", ["Ver detalle", "Nueva", "Editar", "Eliminar pendiente"], horizontal=True)
    if accion == "Nueva":
        _formulario_actividad(escenario, None)
    elif ids:
        actividad = escenario.actividad(st.selectbox("Actividad", ids))
        if accion == "Ver detalle":
            st.write(f"**{actividad.id}** · {actividad.descripcion} · {actividad.duracion} min · "
                     f"prioridad {actividad.prioridad.value} · {actividad.estado.value}")
            st.write("Necesita: " + "; ".join(str(q) for q in actividad.requisitos))
            st.write("Depende de: " + (", ".join(sorted(actividad.dependencias)) or "ninguna"))
        elif accion == "Editar":
            _formulario_actividad(escenario, actividad)
        elif st.button("Eliminar"):
            escenario.eliminar_actividad(actividad.id)
            st.success(f"{actividad.id} eliminada")


def _formulario_actividad(escenario, actual) -> None:
    inicio_horizonte = escenario.horizonte.inicio
    with st.form("actividad"):
        id = st.text_input("ID", actual.id if actual else "", disabled=actual is not None)
        descripcion = st.text_input("Descripción", actual.descripcion if actual else "")
        duracion = st.number_input("Duración (minutos)", min_value=1, value=actual.duracion if actual else 60)
        prioridades = list(Prioridad)
        prioridad = st.selectbox("Prioridad", prioridades, format_func=lambda p: p.value,
                                 index=prioridades.index(actual.prioridad) if actual else 1)
        c1, c2 = st.columns(2)
        desde = actual.inicio_permitido if actual else inicio_horizonte
        hasta = actual.fecha_limite if actual else inicio_horizonte.replace(hour=17)
        dia_inicio = c1.date_input("Día de inicio permitido", desde.date())
        hora_inicio = c1.time_input("Hora de inicio permitido", desde.time())
        dia_limite = c2.date_input("Día límite", hasta.date())
        hora_limite = c2.time_input("Hora límite", hasta.time())
        st.write("Recursos que necesita")
        requisitos = st.data_editor(pd.DataFrame(
            [{"Tipo": q.tipo.value, "Habilidades": ", ".join(sorted(q.habilidades)), "Cantidad": q.cantidad}
             for q in (actual.requisitos if actual else [])], columns=["Tipo", "Habilidades", "Cantidad"]),
            num_rows="dynamic", key="tabla_requisitos",
            column_config={"Tipo": st.column_config.SelectboxColumn(options=[t.value for t in TipoRecurso])})
        otras = [a.id for a in escenario.actividades() if not actual or a.id != actual.id]
        dependencias = st.multiselect("Depende de", otras, sorted(actual.dependencias) if actual else [])
        if st.form_submit_button("Guardar actividad", type="primary"):
            lista = [Requisito(TipoRecurso(f["Tipo"]), set(str(f["Habilidades"]).split(",")), int(f["Cantidad"]))
                     for f in requisitos.dropna().to_dict("records")]
            actividad = Actividad(actual.id if actual else id, descripcion, int(duracion), prioridad,
                                  datetime.combine(dia_inicio, hora_inicio), datetime.combine(dia_limite, hora_limite),
                                  lista, set(dependencias), actual.estado if actual else EstadoActividad.PENDIENTE)
            if actual:
                escenario.editar_actividad(actividad)
            else:
                escenario.agregar_actividad(actividad)
            st.success(f"Actividad {actividad.id} guardada")


# ----- Historial (RF-10) -----

def pagina_historial() -> None:
    repo = repositorio()
    st.subheader("Ejecuciones guardadas")
    filas = repo.listar_ejecuciones()
    st.dataframe(pd.DataFrame(filas, columns=["ID", "Fecha", "Algoritmo", "Semilla", "Estado", "Escenario"]),
                 hide_index=True)
    if filas:
        id = st.selectbox("Ejecución", [f[0] for f in filas])
        ejecucion = repo.abrir_ejecucion(id)
        c1, c2, c3 = st.columns(3)
        c1.download_button("Exportar JSON", exportar_ejecucion(ejecucion), f"{id}.json")
        c2.download_button("Exportar asignaciones CSV", asignaciones_csv(ejecucion), f"{id}.csv")
        if c3.button("Ejecutar de nuevo"):
            if ejecucion.algoritmo == PlanificadorInicial.nombre:
                nueva = PlanificadorInicial().ejecutar(ejecucion.escenario)
            else:
                nueva = PlanificadorGenetico(ParametrosGeneticos(**ejecucion.parametros)).ejecutar(ejecucion.escenario)
            igual = nueva.plan.asignaciones == ejecucion.plan.asignaciones
            st.info("Se obtuvo el mismo plan: la ejecución es reproducible." if igual
                    else "El plan nuevo es distinto al guardado.")
        if st.checkbox(f"Confirmo que quiero eliminar {id}") and st.button("Eliminar ejecución"):
            repo.eliminar_ejecucion(id)
            st.success(f"{id} eliminada")
        mostrar_ejecucion(ejecucion)

    st.subheader("Escenarios guardados")
    escenarios = repo.listar_escenarios()
    st.dataframe(pd.DataFrame(escenarios, columns=["ID", "Nombre", "Fecha", "Semilla"]), hide_index=True)
    if escenarios:
        id = st.selectbox("Escenario", [f[0] for f in escenarios])
        if st.checkbox(f"Confirmo que quiero eliminar {id}") and st.button("Eliminar escenario"):
            repo.eliminar_escenario(id)
            st.success(f"{id} eliminado")
