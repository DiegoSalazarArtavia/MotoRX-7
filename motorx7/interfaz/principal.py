"""Menú principal de la interfaz (RF-11)."""

from __future__ import annotations

import streamlit as st

from motorx7.dominio import ErrorMotoRX7

from . import paginas_datos as datos
from . import paginas_procesos as procesos
from .comunes import escenario_activo

PAGINAS = {
    "Escenarios": datos.pagina_escenarios,
    "Recursos": datos.pagina_recursos,
    "Actividades": datos.pagina_actividades,
    "Validar planificación": procesos.pagina_validar,
    "Algoritmo inicial": procesos.pagina_inicial,
    "Algoritmo genético": procesos.pagina_genetico,
    "Comparación de resultados": procesos.pagina_comparacion,
    "Secuencial y paralelo": procesos.pagina_paralelo,
    "Análisis funcional": procesos.pagina_funcional,
    "Historial": datos.pagina_historial,
}


def main() -> None:
    st.set_page_config(page_title="Plan MotoRX-7", layout="wide")
    st.sidebar.title("Plan MotoRX-7")
    pagina = st.sidebar.radio("Menú principal", list(PAGINAS))
    escenario = escenario_activo()
    st.sidebar.caption(f"Escenario activo: {escenario.nombre if escenario else 'ninguno'}")
    st.title(pagina)
    try:
        PAGINAS[pagina]()
    except ErrorMotoRX7 as error:
        st.error(str(error))  # los errores de validación se muestran sin cerrar la app
