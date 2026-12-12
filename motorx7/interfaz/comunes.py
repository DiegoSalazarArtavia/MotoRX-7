"""Funciones que usan varias páginas: base de datos, escenario activo y tablas de resultados."""

from __future__ import annotations

from pathlib import Path

import pandas as pd
import streamlit as st

from motorx7.dominio import Ejecucion, ErrorOperacion, Escenario, Informe
from motorx7.persistencia import Repositorio

RUTA_BD = Path(__file__).resolve().parents[2] / "datos" / "historial.db"


def repositorio() -> Repositorio:
    return Repositorio(RUTA_BD)


def escenario_activo() -> Escenario | None:
    return st.session_state.get("escenario")


def usar_escenario(escenario: Escenario) -> None:
    st.session_state["escenario"] = escenario


def exigir_escenario() -> Escenario:
    escenario = escenario_activo()
    if escenario is None:
        raise ErrorOperacion("Debe cargar o generar un escenario")
    return escenario


def elegir_ejecucion(texto: str, clave: str) -> Ejecucion | None:
    """Lista desplegable con las ejecuciones guardadas. Devuelve la elegida."""
    filas = repositorio().listar_ejecuciones()
    if not filas:
        st.info("Todavía no hay ejecuciones guardadas. Ejecute primero un algoritmo.")
        return None
    opciones = {f"{f[0]} · {f[2]} · {f[5]} · {f[4]}": f[0] for f in filas}
    elegida = st.selectbox(texto, list(opciones), key=clave)
    return repositorio().abrir_ejecucion(opciones[elegida])


def mostrar_informe(informe: Informe) -> None:
    if informe.factible:
        st.success("Estado: FACTIBLE (no hay violaciones de restricciones duras)")
    else:
        st.error(f"Estado: NO FACTIBLE ({len(informe.incidencias)} violaciones)")
        st.dataframe(pd.DataFrame([{"Regla": i.regla, "Actividad": i.actividad_id, "Recurso": i.recurso_id,
                                    "Descripción": i.descripcion, "Datos": str(i.contexto or "")}
                                   for i in informe.incidencias]), hide_index=True)
    st.subheader("Retrasos (penalización, no violación)")
    if informe.retrasos:
        st.dataframe(pd.DataFrame([{"Actividad": r.actividad_id, "Minutos de retraso": r.minutos}
                                   for r in informe.retrasos]), hide_index=True)
    else:
        st.write("Ninguna actividad termina después de su fecha límite.")


def mostrar_ejecucion(e: Ejecucion) -> None:
    m = e.metricas
    st.subheader(f"Resultado {e.id or ''} · {e.algoritmo}")
    c1, c2, c3, c4 = st.columns(4)
    c1.metric("Asignadas", m.asignadas)
    c1.metric("Pendientes", m.pendientes)
    c2.metric("Costo total", f"₡{m.costo:,.0f}")
    c2.metric("Retraso total", f"{m.retraso} min")
    c3.metric("Aptitud", f"{m.aptitud:.4f}")
    c3.metric("Estado", "FACTIBLE" if m.factible else "NO FACTIBLE")
    c4.metric("Tiempo de cómputo", f"{m.tiempo:.3f} s")
    c4.metric("Utilización", f"{m.utilizacion:.0%}")

    retrasos = {r.actividad_id: r.minutos for r in e.informe.retrasos}
    filas = [{"Actividad": s.actividad_id, "Recursos": ", ".join(s.recursos),
              "Inicio": f"{s.inicio:%d/%m %H:%M}", "Fin": f"{s.fin:%d/%m %H:%M}",
              "Costo (₡)": round(sum(e.escenario.recurso(r).costo(s.intervalo.minutos) for r in s.recursos)),
              "Retraso (min)": retrasos.get(s.actividad_id, 0), "Estado": "asignada"}
             for s in e.plan.asignaciones]
    filas += [{"Actividad": id, "Recursos": "", "Inicio": "", "Fin": "", "Costo (₡)": 0, "Retraso (min)": 0,
               "Estado": "pendiente"} for id in e.plan.pendientes]
    st.dataframe(pd.DataFrame(filas), hide_index=True)

    if e.plan.pendientes:
        st.write("**Motivos de no asignación**")
        st.dataframe(pd.DataFrame([{"Actividad": a, "Motivo": m} for a, m in e.plan.pendientes.items()]),
                     hide_index=True)
    st.caption(f"Parámetros: {e.parametros} · Semilla: {e.semilla}")
    if e.evolucion:
        st.write(f"**Evolución de la aptitud** ({len(e.evolucion)} generaciones)")
        st.line_chart(pd.DataFrame(e.evolucion).set_index("generacion")[["mejor", "promedio"]])
