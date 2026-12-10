"""Páginas de administración: escenarios, recursos, actividades e historial."""

from __future__ import annotations

from dataclasses import replace
from datetime import date, timedelta

import streamlit as st

from motorx7.algoritmos import recrear_planificador
from motorx7.dominio import (
    Actividad,
    Escenario,
    EstadoActividad,
    Intervalo,
    Prioridad,
    Recurso,
    Requisito,
    TipoRecurso,
    crear_recurso,
)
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
    version_formularios,
)
from .formularios import (
    ETIQUETAS_TIPO,
    Horario,
    habilidades_conocidas,
    horario_de,
    horizonte_semanal,
    intervalo_de_fila,
    intervalos_de,
    requisitos_sin_recurso,
    siguiente_id,
    tabla_de_intervalos,
)


def pagina_escenarios() -> None:
    st.write("Un escenario reúne los recursos y los trabajos del taller. Elija cómo empezar:")
    ejemplo, azar, vacio, guardado = st.tabs(["Ejemplo", "Datos al azar", "Taller vacío", "Guardados"])
    with ejemplo:
        st.write("Cinco trabajos y siete recursos. Es la mejor opción para conocer la aplicación.")
        if st.button("Usar caso de demostración", type="primary", key="demo"):
            usar_escenario(caso_demostracion(), "Caso de demostración cargado")
    with azar:
        tamano = st.selectbox("Tamaño (actividades/recursos)", list(Tamano), format_func=lambda t: t.etiqueta,
                              key="tamano")
        semilla = st.number_input("Semilla", value=2026, step=1, key="semilla_escenario",
                                  help="El mismo número produce siempre los mismos datos")
        if st.button("Generar", type="primary", key="generar"):
            escenario = generar_escenario(tamano, int(semilla))
            usar_escenario(escenario, f"Escenario generado: {escenario.nombre}")
    with vacio:
        nombre = st.text_input("Nombre", "Mi taller", key="nuevo_nombre")
        hoy = date.today()
        inicio = st.date_input("Primer día", hoy + timedelta(days=(7 - hoy.weekday()) % 7), format="DD/MM/YYYY",
                               key="nuevo_inicio")
        dias = st.number_input("Días hábiles por planificar", value=5, min_value=1, max_value=60, step=1,
                               key="nuevo_dias")
        if st.button("Crear taller vacío", type="primary", key="crear_vacio"):
            usar_escenario(Escenario(nombre, horizonte_semanal(inicio, int(dias))),
                           "Taller creado. Agregue primero los recursos y después las actividades.")
    with guardado:
        fichas = {f.id: f for f in repositorio().listar_escenarios()}
        if fichas:
            elegido = st.selectbox(
                "Escenario guardado", list(fichas), key="escenario_guardado",
                format_func=lambda i: f"{i} · {fichas[i].nombre} · {fichas[i].fecha.replace('T', ' ')}")
            if st.button("Cargar guardado", type="primary", key="cargar"):
                usar_escenario(repositorio().abrir_escenario(elegido), f"Escenario {elegido} cargado")
        else:
            st.caption("Todavía no hay escenarios guardados. Use «Guardar escenario» en el menú lateral.")

    escenario = escenario_actual()
    if escenario is not None:
        st.divider()
        _mostrar_resumen(escenario)
    with st.expander("Opciones avanzadas: compartir escenarios como archivo"):
        st.caption("Solo hace falta para pasar un escenario a otra computadora.")
        if escenario is not None:
            st.download_button("Exportar JSON", escribir_texto_escenario(escenario), "escenario.json",
                               "application/json")
        archivo = st.file_uploader("Importar un archivo JSON", type="json")
        if archivo and st.button("Importar archivo"):
            importado = leer_texto_escenario(archivo.getvalue())
            usar_escenario(importado, f"Escenario importado: {importado.nombre}")


def _mostrar_resumen(escenario: Escenario) -> None:
    st.subheader(f"Resumen: {escenario.nombre}")
    columnas = st.columns(4)
    columnas[0].metric("Actividades", len(escenario.actividades))
    columnas[1].metric("Recursos", len(escenario.recursos))
    columnas[2].metric("Dependencias", sum(len(a.dependencias) for a in escenario.actividades.values()))
    columnas[3].metric("Semilla", "—" if escenario.semilla is None else str(escenario.semilla))
    st.caption(f"Horizonte: {escenario.horizonte}")
    tabla([{"Prioridad": str(p), "Actividades": len(ids)}
           for p, ids in agrupar_por_prioridad(escenario.actividades.values()).items()])


def pagina_recursos() -> None:
    escenario = exigir_escenario()
    if escenario.recursos:
        tabla([{"ID": r.id, "Nombre": r.nombre, "Tipo": str(r.tipo), "Habilidades": ", ".join(sorted(r.habilidades)),
                "Capacidad": r.capacidad, "Costo/hora (₡)": r.costo_hora,
                "Disponibilidad": "; ".join(map(str, r.disponibilidad)),
                "Estado": "activo" if r.activo else "inactivo"} for r in escenario.recursos.values()])
        accion = st.radio("Acción", ["Consultar", "Nuevo", "Editar", "Desactivar"], horizontal=True,
                          key="accion_recurso")
    else:
        st.info("Este taller aún no tiene recursos. Agregue el primero.")
        accion = "Nuevo"
    if accion == "Nuevo":
        _formulario_recurso(escenario, None)
        return
    actual = escenario.recursos[st.selectbox(
        "Recurso", list(escenario.recursos), key="recurso",
        format_func=lambda i: f"{i} · {escenario.recursos[i].nombre}")]
    if accion == "Consultar":
        st.write(actual.describir_ocupacion())
        st.dataframe(tabla_de_intervalos(actual.disponibilidad), hide_index=True)
    elif accion == "Editar":
        _formulario_recurso(escenario, actual)
    else:
        st.caption("El recurso deja de usarse en ejecuciones nuevas; el historial no cambia.")
        if st.button("Desactivar", disabled=not actual.activo, key="desactivar"):
            escenario.desactivar_recurso(actual.id)
            avisar(f"Recurso {actual.id} desactivado")


def _formulario_recurso(escenario: Escenario, actual: Recurso | None) -> None:
    clave = f"{actual.id if actual else 'nuevo'}_{version_formularios()}"
    izquierda, derecha = st.columns(2)
    identificador = izquierda.text_input("ID", actual.id if actual else siguiente_id("R", escenario.recursos),
                                         disabled=actual is not None, key=f"r_id_{clave}")
    nombre = izquierda.text_input("Nombre", actual.nombre if actual else "", key=f"r_nombre_{clave}")
    tipos = list(TipoRecurso)
    tipo = izquierda.selectbox("Tipo", tipos, index=tipos.index(actual.tipo) if actual else 0,
                               format_func=ETIQUETAS_TIPO.get, key=f"r_tipo_{clave}")
    habilidades = derecha.multiselect(
        "¿Qué sabe hacer o para qué sirve?", habilidades_conocidas(escenario, tipo), accept_new_options=True,
        default=sorted(actual.habilidades) if actual and actual.tipo is tipo else [],
        placeholder="Elija o escriba una nueva", key=f"r_hab_{clave}_{tipo.name}")
    capacidad = derecha.number_input("¿Cuántos trabajos atiende a la vez?", value=actual.capacidad if actual else 1,
                                     step=1, key=f"r_cap_{clave}")
    costo = derecha.number_input("Costo por hora (₡)", value=actual.costo_hora if actual else 5000.0, step=250.0,
                                 format="%.2f", key=f"r_costo_{clave}")
    disponibilidad = _elegir_horario(escenario.horizonte, actual, clave)
    activo = st.checkbox("Activo", actual.activo if actual else True, key=f"r_activo_{clave}")
    if st.button("Guardar recurso", type="primary", key="guardar_recurso"):
        recurso = crear_recurso(
            tipo, id=identificador, nombre=nombre, capacidad=int(capacidad), costo_hora=costo, habilidades=habilidades,
            disponibilidad=[intervalo_de_fila(f) for f in disponibilidad], activo=activo)
        (escenario.actualizar_recurso if actual else escenario.agregar_recurso)(recurso)
        avisar(f"Recurso {recurso.id} guardado")


def _elegir_horario(horizonte: Intervalo, actual: Recurso | None, clave: str) -> list[dict]:
    """Devuelve filas {Inicio, Fin}; se convierten y validan solo al guardar."""
    horarios = list(Horario)
    previo = horario_de(actual.disponibilidad, horizonte) if actual else Horario.COMPLETO
    horario = st.selectbox("Horario", horarios, index=horarios.index(previo), key=f"r_horario_{clave}")
    if horario is not Horario.PERSONALIZADO:
        return tabla_de_intervalos(intervalos_de(horario, horizonte)).to_dict("records")
    st.caption("Cada fila es un rato en que está disponible. Para una ausencia, borre la fila o cambie sus horas.")
    base = actual.disponibilidad if actual else intervalos_de(Horario.COMPLETO, horizonte)
    columna = st.column_config.DatetimeColumn(format="DD/MM/YYYY HH:mm", step=60)
    return st.data_editor(tabla_de_intervalos(base), hide_index=True, num_rows="dynamic",
                          column_config={"Inicio": columna, "Fin": columna},
                          key=f"r_intervalos_{clave}").to_dict("records")


def pagina_actividades() -> None:
    escenario = exigir_escenario()
    if escenario.actividades:
        tabla([{"ID": a.id, "Descripción": a.descripcion, "Duración (min)": a.duracion, "Prioridad": str(a.prioridad),
                "Inicio permitido": a.inicio_permitido, "Fecha límite": a.fecha_limite,
                "Requisitos": "; ".join(map(str, a.requisitos)), "Dependencias": ", ".join(sorted(a.dependencias)),
                "Estado": str(a.estado)} for a in escenario.actividades.values()])
        accion = st.radio("Acción", ["Ver detalle", "Nueva", "Editar", "Eliminar pendiente"], horizontal=True,
                          key="accion_actividad")
    else:
        st.info("Este taller aún no tiene actividades. Agregue la primera.")
        accion = "Nueva"
    if accion == "Nueva":
        _formulario_actividad(escenario, None)
        return
    actual = escenario.actividades[st.selectbox(
        "Actividad", list(escenario.actividades), key="actividad",
        format_func=lambda i: f"{i} · {escenario.actividades[i].descripcion}")]
    if accion == "Ver detalle":
        dependientes = sorted(a.id for a in escenario.actividades.values() if actual.id in a.dependencias)
        st.markdown(f"**{actual.id} · {actual.descripcion}**\n\n"
                    f"- Necesita: {'; '.join(map(str, actual.requisitos))}\n"
                    f"- Depende de: {', '.join(sorted(actual.dependencias)) or 'ninguna'}\n"
                    f"- Dependen de ella: {', '.join(dependientes) or 'ninguna'}")
    elif accion == "Editar":
        _formulario_actividad(escenario, actual)
    else:
        confirmada = st.checkbox(f"Confirmo que deseo eliminar {actual.id}", key=f"confirmar_{actual.id}")
        if st.button("Eliminar", disabled=not confirmada, key="eliminar_actividad"):
            escenario.eliminar_actividad(actual.id)
            avisar(f"Actividad {actual.id} eliminada")


def _formulario_actividad(escenario: Escenario, actual: Actividad | None) -> None:
    clave = f"{actual.id if actual else 'nueva'}_{version_formularios()}"
    izquierda, derecha = st.columns(2)
    identificador = izquierda.text_input("ID", actual.id if actual else siguiente_id("A", escenario.actividades),
                                         disabled=actual is not None, key=f"a_id_{clave}")
    descripcion = izquierda.text_input("¿Qué hay que hacer?", actual.descripcion if actual else "",
                                       placeholder="Revisión de frenos · vehículo 1", key=f"a_desc_{clave}")
    horas_previas, minutos_previos = divmod(actual.duracion if actual else 60, 60)
    c_horas, c_minutos = izquierda.columns(2)
    horas = c_horas.number_input("Duración: horas", value=horas_previas, min_value=0, step=1, key=f"a_horas_{clave}")
    minutos = c_minutos.number_input("y minutos", value=minutos_previos, min_value=0, max_value=59, step=15,
                                     key=f"a_min_{clave}")
    prioridades, estados = list(Prioridad), list(EstadoActividad)
    prioridad = derecha.selectbox("Prioridad", prioridades, key=f"a_prio_{clave}",
                                  index=prioridades.index(actual.prioridad) if actual else 1)
    inicio = derecha.datetime_input("Puede empezar desde", format="DD/MM/YYYY", key=f"a_ini_{clave}",
                                    value=actual.inicio_permitido if actual else escenario.horizonte.inicio)
    limite = derecha.datetime_input("Debe estar lista para", format="DD/MM/YYYY", key=f"a_lim_{clave}",
                                    value=actual.fecha_limite if actual else escenario.horizonte.fin)
    elegidos = _elegir_requisitos(escenario, actual, clave)
    dependencias = st.multiselect(
        "¿Qué trabajos deben terminar antes?", [i for i in escenario.actividades if not actual or i != actual.id],
        default=sorted(actual.dependencias) if actual else [], placeholder="Ninguno", key=f"a_dep_{clave}",
        format_func=lambda i: f"{i} · {escenario.actividades[i].descripcion}" if i in escenario.actividades else i)
    estado = st.selectbox("Estado", estados, index=estados.index(actual.estado) if actual else 0,
                          help="Solo se planifican las actividades pendientes", key=f"a_est_{clave}")
    if st.button("Guardar actividad", type="primary", key="guardar_actividad"):
        requisitos = tuple(Requisito(*datos) for datos in elegidos)
        nueva = Actividad(identificador, descripcion, int(horas) * 60 + int(minutos), prioridad, inicio, limite,
                          requisitos, frozenset(dependencias), estado)
        (escenario.actualizar_actividad if actual else escenario.agregar_actividad)(nueva)
        faltantes = requisitos_sin_recurso(escenario, requisitos)
        avisar(f"Actividad {nueva.id} guardada" + (
            f". Atención: hoy no hay recursos activos suficientes para {'; '.join(map(str, faltantes))}"
            if faltantes else ""))


def _elegir_requisitos(escenario: Escenario, actual: Actividad | None,
                       clave: str) -> list[tuple[TipoRecurso, list[str], int]]:
    """Una fila de controles por requisito; se validan solo al guardar."""
    st.markdown("**¿Qué necesita este trabajo?**")
    previos = actual.requisitos if actual else ()
    tipos = list(TipoRecurso)
    filas = st.number_input("Clases de recursos distintas", value=len(previos) or 1, min_value=1, max_value=10, step=1,
                            help="Por ejemplo, 3 si necesita un mecánico, un elevador y una bahía", key=f"a_filas_{clave}")
    elegidos = []
    for n in range(int(filas)):
        previo = previos[n] if n < len(previos) else None
        c_tipo, c_habilidades, c_cantidad = st.columns([2, 4, 1])
        tipo = c_tipo.selectbox("Tipo", tipos, index=tipos.index(previo.tipo) if previo else n % len(tipos),
                                format_func=ETIQUETAS_TIPO.get, key=f"a_tipo_{n}_{clave}")
        habilidades = c_habilidades.multiselect(
            "Que sepa o sirva para", habilidades_conocidas(escenario, tipo), accept_new_options=True,
            default=sorted(previo.habilidades) if previo and previo.tipo is tipo else [],
            placeholder="Elija o escriba una nueva", key=f"a_hab_{n}_{tipo.name}_{clave}")
        cantidad = c_cantidad.number_input("Cantidad", value=previo.cantidad if previo else 1, min_value=1, step=1,
                                           key=f"a_cant_{n}_{clave}")
        elegidos.append((tipo, habilidades, int(cantidad)))
    return elegidos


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
