"""Estado de sesión y componentes compartidos por las páginas."""

from __future__ import annotations

import os
from collections.abc import Iterable
from datetime import datetime
from pathlib import Path

import altair as alt
import pandas as pd
import streamlit as st

from motorx7.dominio import Asignacion, Escenario, Informe, Prioridad, minutos_entre
from motorx7.dominio.ejecucion import Ejecucion
from motorx7.funcional.transformaciones import costo_asignacion
from motorx7.persistencia import Repositorio

RAIZ = Path(__file__).resolve().parents[2]


def repositorio() -> Repositorio:
    return Repositorio(os.environ.get("MOTORX7_BD", RAIZ / "datos" / "motorx7.db"))


def escenario_actual() -> Escenario | None:
    return st.session_state.get("escenario")


def usar_escenario(escenario: Escenario, mensaje: str) -> None:
    st.session_state["escenario"] = escenario
    for resultado in ("medicion", "ultima_inicial", "ultima_genetica"):
        st.session_state.pop(resultado, None)
    avisar(mensaje)


def ir_a(pagina: str) -> None:
    """Cambia de página; debe usarse como on_click, antes de que se dibuje el menú."""
    st.session_state["pagina"] = pagina


def avisar(mensaje: str) -> None:
    """Deja un mensaje de éxito que sobrevive a la recarga de la página y reinicia los formularios."""
    st.session_state["aviso"] = mensaje
    st.session_state["version"] = version_formularios() + 1
    st.rerun()


def version_formularios() -> int:
    """Forma parte de la clave de cada campo: al cambiar, los campos vuelven a su valor inicial."""
    return st.session_state.get("version", 0)


def mostrar_aviso() -> None:
    if mensaje := st.session_state.pop("aviso", None):
        st.success(mensaje)


def exigir_escenario() -> Escenario:
    escenario = escenario_actual()
    if escenario is None:
        st.warning("Debe cargar o generar un escenario")
        st.button("Ir a Escenarios", on_click=ir_a, args=("Escenarios",), key="ir_escenarios")
        st.stop()
    return escenario


def elegir_ejecucion(etiqueta: str, clave: str, indice: int = 0) -> Ejecucion:
    fichas = repositorio().listar_ejecuciones()
    if not fichas:
        st.warning("Todavía no hay ejecuciones guardadas. Ejecute primero un algoritmo.")
        st.stop()
    textos = {f.id: f"{f.id} · {f.algoritmo} · {f.escenario} · {f.fecha.replace('T', ' ')}" for f in fichas}
    elegida = st.selectbox(etiqueta, list(textos), format_func=textos.get, key=clave,
                           index=min(indice, len(fichas) - 1))
    return repositorio().abrir_ejecucion(elegida)


def tabla(filas: list[dict[str, object]]) -> None:
    st.dataframe(pd.DataFrame(filas), hide_index=True)


def mostrar_informe(informe: Informe) -> None:
    (st.success if informe.factible else st.error)(f"Estado global: {informe.estado}")
    if informe.incidencias:
        st.markdown("**Restricciones duras incumplidas**")
        tabla([{"Regla": i.regla, "Actividad": i.actividad_id or "—", "Recurso": i.recurso_id or "—",
                "Descripción": i.descripcion, "Contexto": "; ".join(f"{k}: {v}" for k, v in i.contexto.items())}
               for i in informe.incidencias])
    st.markdown("**Retrasos (penalización, no invalidan el plan)**")
    if informe.retrasos:
        tabla([{"Actividad": r.actividad_id, "Retraso (min)": r.minutos} for r in informe.retrasos])
    else:
        st.caption("Ninguna actividad termina después de su fecha límite.")


def asignar_carriles(asignaciones: Iterable[Asignacion]) -> list[tuple[Asignacion, int]]:
    """Carril visual de cada uso de un recurso: los simultáneos quedan en carriles distintos."""
    fines: list[datetime] = []
    resultado = []
    for s in sorted(asignaciones, key=lambda s: (s.inicio, s.fin, s.actividad_id)):
        carril = next((n for n, fin in enumerate(fines) if fin <= s.inicio), len(fines))
        fines[carril:carril + 1] = [s.fin]
        resultado.append((s, carril))
    return resultado


def mostrar_cronograma(e: Ejecucion) -> None:
    filas = []
    for r in sorted({r for s in e.plan.asignaciones for r in s.recursos}):
        for s, carril in asignar_carriles(s for s in e.plan.asignaciones if r in s.recursos):
            filas.append({"Recurso": f"{r} {e.escenario.recursos[r].nombre}" + (f" ({carril + 1})" if carril else ""),
                          "Inicio": s.inicio, "Fin": s.fin, "Actividad": s.actividad_id,
                          "Prioridad": str(e.escenario.actividades[s.actividad_id].prioridad)})
    if not filas:
        st.caption("No hay actividades asignadas.")
        return
    prioridades = [str(p) for p in Prioridad]
    st.altair_chart(alt.Chart(pd.DataFrame(filas)).mark_bar(stroke="white").encode(
        x=alt.X("Inicio:T", title="Horario", axis=alt.Axis(format="%d/%m %H:%M", labelOverlap=True)), x2="Fin:T",
        y=alt.Y("Recurso:N", title=None, axis=alt.Axis(labelLimit=260)),
        color=alt.Color("Prioridad:N", sort=prioridades, scale=alt.Scale(
            domain=prioridades, range=["#84b9f3", "#338ced", "#1b64be", "#0e3d7e"])),
        tooltip=["Actividad", "Recurso", "Prioridad", alt.Tooltip("Inicio:T", format="%d/%m %H:%M"),
                 alt.Tooltip("Fin:T", format="%d/%m %H:%M")]))


def mostrar_ejecucion(e: Ejecucion) -> None:
    """Muestra lo guardado; no recalcula la planificación."""
    m = e.metricas
    st.subheader(f"Ejecución {e.id} · {e.algoritmo}")
    semilla = "no aplica" if e.semilla is None else e.semilla
    st.caption(f"{e.escenario.nombre} · {e.fecha:%d/%m/%Y %H:%M:%S} · semilla: {semilla}")
    columnas = st.columns(6)
    for columna, (nombre, valor) in zip(columnas, (
            ("Estado", e.informe.estado), ("Asignadas", f"{m.asignadas}/{m.total}"), ("Costo", f"₡{m.costo:,.0f}"),
            ("Retraso", f"{m.retraso_min:,} min"), ("Aptitud", f"{m.aptitud:.4f}"), ("Tiempo", f"{m.tiempo_s:.3f} s"))):
        columna.metric(nombre, valor)

    plan, cronograma, diagnostico, parametros = st.tabs(["Plan", "Cronograma", "Diagnóstico", "Parámetros"])
    costo = costo_asignacion(e.escenario.recursos)
    with plan:
        tabla([{"Actividad": s.actividad_id, "Descripción": e.escenario.actividades[s.actividad_id].descripcion,
                "Recursos": ", ".join(s.recursos), "Inicio": s.inicio, "Fin": s.fin, "Costo (₡)": costo(s),
                "Retraso (min)": max(0, minutos_entre(e.escenario.actividades[s.actividad_id].fecha_limite, s.fin)),
                "Estado": "asignada"} for s in e.plan.asignaciones])
        if e.plan.pendientes:
            st.markdown("**Actividades pendientes y su causa**")
            tabla([{"Actividad": a, "Descripción": e.escenario.actividades[a].descripcion, "Motivo": motivo}
                   for a, motivo in e.plan.pendientes.items()])
    with cronograma:
        mostrar_cronograma(e)
    with diagnostico:
        mostrar_informe(e.informe)
    with parametros:
        st.json({"algoritmo": e.algoritmo, "semilla": e.semilla, **e.parametros})
    if e.evolucion:
        st.markdown(f"**Evolución de la aptitud** ({e.evolucion[-1].numero} generaciones ejecutadas)")
        evolucion = pd.DataFrame([{"Generación": g.numero, "Mejor": g.mejor, "Promedio": g.promedio,
                                   "Factibles": g.factibles} for g in e.evolucion])
        largo = evolucion.melt("Generación", ["Mejor", "Promedio"], "Serie", "Aptitud")
        st.altair_chart(alt.Chart(largo).mark_line().encode(
            x="Generación:Q", y=alt.Y("Aptitud:Q", scale=alt.Scale(zero=False)), color="Serie:N"))
        with st.expander("Ver tabla de evolución"):
            st.dataframe(evolucion, hide_index=True)
