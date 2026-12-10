"""Menú principal de la interfaz Streamlit."""

from __future__ import annotations

import streamlit as st

from motorx7.dominio import ErrorMotoRX7

from . import paginas_datos as datos
from . import paginas_procesos as procesos
from .comunes import avisar, escenario_actual, mostrar_aviso, repositorio
from .pagina_inicio import pagina_inicio

PAGINAS = {
    "Inicio": pagina_inicio,
    "Escenarios": datos.pagina_escenarios,
    "Recursos": datos.pagina_recursos,
    "Actividades": datos.pagina_actividades,
    "Algoritmo inicial": procesos.pagina_inicial,
    "Validar planificación": procesos.pagina_validar,
    "Optimización genética": procesos.pagina_genetico,
    "Comparación de resultados": procesos.pagina_comparacion,
    "Secuencial y paralelo": procesos.pagina_paralelo,
    "Análisis funcional": procesos.pagina_funcional,
    "Historial y persistencia": datos.pagina_historial,
}


def main() -> None:
    st.set_page_config(page_title="Plan MotoRX-7", layout="wide")
    st.sidebar.title("Plan MotoRX-7")
    st.sidebar.caption("Taller Mecánico Seis Pistones")
    pagina = st.sidebar.radio("Menú principal", list(PAGINAS), key="pagina")
    escenario = escenario_actual()
    st.sidebar.divider()
    st.sidebar.caption(f"Escenario activo: {escenario.nombre if escenario else 'ninguno'}")
    guardar = escenario is not None and st.sidebar.button(
        "Guardar escenario", key="guardar_escenario", help="Conserva los cambios de recursos y actividades")
    st.title(pagina)
    mostrar_aviso()
    try:
        if guardar:
            avisar(f"Escenario guardado con ID {repositorio().guardar_escenario(escenario)}")
        PAGINAS[pagina]()
    except ErrorMotoRX7 as error:
        st.error(str(error))
