"""Páginas de administración: escenarios, recursos, actividades e historial."""

from __future__ import annotations

from dataclasses import replace

import streamlit as st

from motorx7.algoritmos import recrear_planificador
from motorx7.dominio import Actividad, EstadoActividad, Prioridad, TipoRecurso, crear_recurso
from motorx7.escenarios import Tamano, caso_demostracion, generar_escenario
from motorx7.funcional.transformaciones import agrupar_por_prioridad
from motorx7.persistencia import asignaciones_a_csv, escribir_texto_escenario, huella_plan, leer_texto_escenario

from .comunes import (
    avisar,
    escenario_actual,
    exigir_escenario,
    mostrar_ejecucion,
    repositorio,
    tabla,
    usar_escenario,
)
from .formularios import (
    FORMATO,
    escribir_disponibilidad,
    escribir_requisitos,
    leer_disponibilidad,
    leer_fecha,
    leer_lista,
    leer_requisitos,
)


def pagina_escenarios() -> None:
    generar, cargar = st.columns(2)
    with generar:
        st.subheader("Generar")
        tamano = st.selectbox("Tamaño (actividades/recursos)", list(Tamano), format_func=lambda t: t.etiqueta,
                              key="tamano")
        semilla = st.number_input("Semilla", value=2026, step=1, key="semilla_escenario")
        if st.button("Generar", type="primary", key="generar"):
            escenario = generar_escenario(tamano, int(semilla))
            usar_escenario(escenario, f"Escenario generado: {escenario.nombre}")
        if st.button("Usar caso de demostración", key="demo"):
            usar_escenario(caso_demostracion(), "Caso de demostración cargado")
    with cargar:
        st.subheader("Cargar")
        fichas = {f.id: f for f in repositorio().listar_escenarios()}
        if fichas:
            elegido = st.selectbox("Escenario guardado", list(fichas), key="escenario_guardado",
                                   format_func=lambda i: f"{i} · {fichas[i].nombre} · {fichas[i].fecha}")
            if st.button("Cargar guardado", key="cargar"):
                usar_escenario(repositorio().abrir_escenario(elegido), f"Escenario {elegido} cargado")
        archivo = st.file_uploader("Archivo JSON", type="json")
        if archivo and st.button("Importar archivo"):
            escenario = leer_texto_escenario(archivo.getvalue())
            usar_escenario(escenario, f"Escenario importado: {escenario.nombre}")

    escenario = escenario_actual()
    if escenario is None:
        st.info("Aún no hay un escenario activo.")
        return
    st.divider()
    st.subheader(f"Resumen: {escenario.nombre}")
    dependencias = sum(len(a.dependencias) for a in escenario.actividades.values())
    columnas = st.columns(4)
    columnas[0].metric("Actividades", len(escenario.actividades))
    columnas[1].metric("Recursos", len(escenario.recursos))
    columnas[2].metric("Dependencias", dependencias)
    columnas[3].metric("Semilla", "—" if escenario.semilla is None else str(escenario.semilla))
    st.caption(f"Horizonte: {escenario.horizonte}")
    tabla([{"Prioridad": str(p), "Actividades": len(ids)}
           for p, ids in agrupar_por_prioridad(escenario.actividades.values()).items()])
    guardar, exportar = st.columns(2)
    if guardar.button("Guardar escenario", key="guardar_escenario"):
        avisar(f"Escenario guardado con ID {repositorio().guardar_escenario(escenario)}")
    exportar.download_button("Exportar JSON", escribir_texto_escenario(escenario), "escenario.json",
                             "application/json")


def pagina_recursos() -> None:
    escenario = exigir_escenario()
    tabla([{"ID": r.id, "Nombre": r.nombre, "Tipo": str(r.tipo), "Habilidades": ", ".join(sorted(r.habilidades)),
            "Capacidad": r.capacidad, "Costo/hora (₡)": r.costo_hora,
            "Disponibilidad": "; ".join(map(str, r.disponibilidad)), "Estado": "activo" if r.activo else "inactivo"}
           for r in escenario.recursos.values()])
    accion = st.radio("Acción", ["Consultar", "Nuevo", "Editar", "Desactivar"], horizontal=True, key="accion_recurso")
    actual = None
    if accion != "Nuevo":
        if not escenario.recursos:
            st.info("No hay recursos registrados.")
            return
        actual = escenario.recursos[st.selectbox("Recurso", list(escenario.recursos), key="recurso")]
    if accion == "Consultar":
        st.write(actual.describir_ocupacion())
        st.text(escribir_disponibilidad(actual.disponibilidad))
        return
    if accion == "Desactivar":
        st.caption("El recurso deja de usarse en ejecuciones nuevas; el historial no cambia.")
        if st.button("Desactivar", disabled=not actual.activo, key="desactivar"):
            escenario.desactivar_recurso(actual.id)
            avisar(f"Recurso {actual.id} desactivado")
        return
    clave = f"{accion}_{actual.id if actual else ''}"
    with st.form(f"form_recurso_{clave}"):
        identificador = actual.id if actual else st.text_input("ID", key=f"rid_{clave}")
        nombre = st.text_input("Nombre", actual.nombre if actual else "", key=f"rnombre_{clave}")
        tipos = list(TipoRecurso)
        tipo = st.selectbox("Tipo", tipos, index=tipos.index(actual.tipo) if actual else 0, key=f"rtipo_{clave}")
        capacidad = st.number_input("Capacidad", value=actual.capacidad if actual else 1, step=1, key=f"rcap_{clave}")
        costo = st.number_input("Costo por hora (₡)", value=actual.costo_hora if actual else 5000.0, step=250.0,
                                key=f"rcosto_{clave}")
        habilidades = st.text_input("Habilidades (separadas por coma)",
                                    ", ".join(sorted(actual.habilidades)) if actual else "", key=f"rhab_{clave}")
        ejemplo = escribir_disponibilidad([escenario.horizonte])
        disponibilidad = st.text_area("Disponibilidad (una línea por intervalo: inicio a fin)",
                                      escribir_disponibilidad(actual.disponibilidad) if actual else ejemplo,
                                      key=f"rdisp_{clave}")
        activo = st.checkbox("Activo", actual.activo if actual else True, key=f"ractivo_{clave}")
        if st.form_submit_button("Guardar recurso"):
            recurso = crear_recurso(tipo, id=identificador, nombre=nombre, capacidad=int(capacidad),
                                    costo_hora=costo, habilidades=leer_lista(habilidades),
                                    disponibilidad=leer_disponibilidad(disponibilidad), activo=activo)
            (escenario.actualizar_recurso if actual else escenario.agregar_recurso)(recurso)
            avisar(f"Recurso {recurso.id} guardado")


def pagina_actividades() -> None:
    escenario = exigir_escenario()
    tabla([{"ID": a.id, "Descripción": a.descripcion, "Duración (min)": a.duracion, "Prioridad": str(a.prioridad),
            "Inicio permitido": a.inicio_permitido, "Fecha límite": a.fecha_limite,
            "Requisitos": "; ".join(map(str, a.requisitos)), "Dependencias": ", ".join(sorted(a.dependencias)),
            "Estado": str(a.estado)} for a in escenario.actividades.values()])
    accion = st.radio("Acción", ["Ver detalle", "Nueva", "Editar", "Eliminar pendiente"], horizontal=True,
                      key="accion_actividad")
    actual = None
    if accion != "Nueva":
        if not escenario.actividades:
            st.info("No hay actividades registradas.")
            return
        actual = escenario.actividades[st.selectbox("Actividad", list(escenario.actividades), key="actividad")]
    if accion == "Ver detalle":
        dependientes = sorted(a.id for a in escenario.actividades.values() if actual.id in a.dependencias)
        st.markdown(f"**{actual.id} · {actual.descripcion}**\n\n"
                    f"- Depende de: {', '.join(sorted(actual.dependencias)) or 'ninguna'}\n"
                    f"- Dependen de ella: {', '.join(dependientes) or 'ninguna'}")
        st.text(escribir_requisitos(actual.requisitos))
        return
    if accion == "Eliminar pendiente":
        confirmada = st.checkbox(f"Confirmo que deseo eliminar {actual.id}", key=f"confirmar_{actual.id}")
        if st.button("Eliminar", disabled=not confirmada, key="eliminar_actividad"):
            escenario.eliminar_actividad(actual.id)
            avisar(f"Actividad {actual.id} eliminada")
        return
    clave = f"{accion}_{actual.id if actual else ''}"
    with st.form(f"form_actividad_{clave}"):
        identificador = actual.id if actual else st.text_input("ID", key=f"aid_{clave}")
        descripcion = st.text_input("Descripción", actual.descripcion if actual else "", key=f"adesc_{clave}")
        duracion = st.number_input("Duración (min)", value=actual.duracion if actual else 60, step=15,
                                   key=f"adur_{clave}")
        prioridades, estados = list(Prioridad), list(EstadoActividad)
        prioridad = st.selectbox("Prioridad", prioridades, key=f"aprio_{clave}",
                                 index=prioridades.index(actual.prioridad) if actual else 1)
        h = escenario.horizonte
        inicio = st.text_input("Inicio permitido (AAAA-MM-DD HH:MM)", key=f"aini_{clave}",
                               value=f"{actual.inicio_permitido if actual else h.inicio:{FORMATO}}")
        limite = st.text_input("Fecha límite (AAAA-MM-DD HH:MM)", key=f"alim_{clave}",
                               value=f"{actual.fecha_limite if actual else h.fin:{FORMATO}}")
        requisitos = st.text_area(
            "Requisitos (una línea por requisito: tipo | habilidades | cantidad)", key=f"areq_{clave}",
            value=escribir_requisitos(actual.requisitos) if actual else "humano | frenos | 1",
            help="Tipos: humano, equipo, unidad operativa")
        dependencias = st.text_input("Dependencias (IDs separados por coma)", key=f"adep_{clave}",
                                     value=", ".join(sorted(actual.dependencias)) if actual else "")
        estado = st.selectbox("Estado", estados, index=estados.index(actual.estado) if actual else 0,
                              key=f"aest_{clave}")
        if st.form_submit_button("Guardar actividad"):
            nueva = Actividad(identificador, descripcion, int(duracion), prioridad,
                              leer_fecha(inicio, "inicio_permitido"), leer_fecha(limite, "fecha_limite"),
                              leer_requisitos(requisitos), frozenset(leer_lista(dependencias)), estado)
            (escenario.actualizar_actividad if actual else escenario.agregar_actividad)(nueva)
            avisar(f"Actividad {nueva.id} guardada")


def pagina_historial() -> None:
    repo = repositorio()
    escenarios, ejecuciones = repo.listar_escenarios(), repo.listar_ejecuciones()
    st.subheader("Ejecuciones")
    if not ejecuciones:
        st.info("No hay ejecuciones guardadas.")
    else:
        tabla([{"ID": f.id, "Fecha": f.fecha, "Algoritmo": f.algoritmo, "Escenario": f.escenario,
                "Semilla": f.semilla, "Estado": f.estado} for f in ejecuciones])
        elegida = st.selectbox("Ejecución", [f.id for f in ejecuciones], key="ejecucion_historial")
        ejecucion = repo.abrir_ejecucion(elegida)
        c1, c2, c3, c4 = st.columns(4)
        if c1.button("Ejecutar de nuevo", key="repetir"):
            with st.spinner("Repitiendo con los mismos parámetros y semilla…"):
                nueva = recrear_planificador(ejecucion).ejecutar(ejecucion.escenario)
                iguales = huella_plan(nueva.plan) == huella_plan(ejecucion.plan)
                nueva = repo.guardar_ejecucion(replace(nueva, notas={"repite_a": ejecucion.id}))
            avisar(f"{nueva.id} repite a {ejecucion.id}: "
                   + ("el plan es idéntico" if iguales else "ATENCIÓN, el plan es distinto"))
        c2.download_button("Exportar JSON", repo.texto_ejecucion(elegida), f"{elegida}.json", "application/json")
        c3.download_button("Exportar CSV", asignaciones_a_csv(ejecucion).encode("utf-8-sig"), f"{elegida}.csv",
                           "text/csv")
        confirmada = c4.checkbox("Confirmo eliminar", key=f"confirmar_{elegida}")
        if c4.button("Eliminar", disabled=not confirmada, key="eliminar_ejecucion"):
            repo.eliminar_ejecucion(elegida)
            avisar(f"Ejecución {elegida} eliminada")
        mostrar_ejecucion(ejecucion)
    st.divider()
    st.subheader("Escenarios")
    if not escenarios:
        st.info("No hay escenarios guardados.")
        return
    tabla([{"ID": f.id, "Nombre": f.nombre, "Fecha": f.fecha, "Semilla": f.semilla} for f in escenarios])
    elegido = st.selectbox("Escenario", [f.id for f in escenarios], key="escenario_historial")
    c1, c2 = st.columns(2)
    if c1.button("Abrir escenario", key="abrir_escenario"):
        usar_escenario(repo.abrir_escenario(elegido), f"Escenario {elegido} cargado")
    confirmado = c2.checkbox("Confirmo eliminar el escenario", key=f"confirmar_{elegido}")
    if c2.button("Eliminar escenario", disabled=not confirmado, key="eliminar_escenario"):
        repo.eliminar_escenario(elegido)
        avisar(f"Escenario {elegido} eliminado")
