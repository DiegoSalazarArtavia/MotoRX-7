"""Página de inicio: guía paso a paso."""

from __future__ import annotations

import streamlit as st

from motorx7.escenarios import caso_demostracion

from .comunes import escenario_actual, ir_a, usar_escenario


def pagina_inicio() -> None:
    st.write("Esta aplicación arma la agenda del taller: qué recurso atiende cada trabajo y a qué hora, "
             "sin choques de horario.")
    escenario = escenario_actual()
    if escenario is None:
        st.info("¿Primera vez? Pruebe con un ejemplo ya preparado de 5 trabajos.")
        if st.button("Probar con el ejemplo", type="primary", key="demo"):
            usar_escenario(caso_demostracion(), "Ejemplo cargado. Siga con el paso 3.")

    pasos = (
        ("Cargue los datos del taller", "Use el ejemplo, genere datos al azar o cree un taller vacío.",
         "Escenarios", escenario is not None),
        ("Revise recursos y trabajos", "Agregue o cambie mecánicos, equipos, bahías y trabajos por hacer.",
         "Recursos", escenario is not None and bool(escenario.recursos) and bool(escenario.actividades)),
        ("Pida una agenda rápida", "Atiende primero lo más prioritario. Sale al instante.",
         "Algoritmo inicial", "ultima_inicial" in st.session_state),
        ("Pida una agenda optimizada", "Prueba muchas combinaciones y se queda con la mejor. Tarda más.",
         "Optimización genética", "ultima_genetica" in st.session_state),
        ("Compare las dos", "Muestra qué mejoró, qué empeoró y qué quedó igual.",
         "Comparación de resultados", False),
    )
    for numero, (titulo, detalle, pagina, listo) in enumerate(pasos, 1):
        with st.container(border=True):
            texto, accion = st.columns([4, 1], vertical_alignment="center")
            texto.markdown(f"**{numero}. {titulo}**{' ✅' if listo else ''}  \n{detalle}")
            accion.button("Ir", key=f"ir_{numero}", on_click=ir_a, args=(pagina,), width="stretch")

    with st.expander("¿Qué significan los resultados?"):
        st.markdown(
            "- **FACTIBLE:** la agenda se puede cumplir; no rompe ninguna regla.\n"
            "- **Asignadas:** trabajos que entraron en la agenda. Los demás aparecen con su motivo.\n"
            "- **Costo:** lo que cuestan los recursos durante los trabajos.\n"
            "- **Retraso:** minutos de atraso sobre las fechas límite, sumando todos los trabajos.\n"
            "- **Aptitud:** nota general de 0 a 1. Más alta es mejor.")
