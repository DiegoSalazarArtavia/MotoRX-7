"""Apoyo a los formularios: opciones, valores sugeridos y conversiones (sin Streamlit)."""

from __future__ import annotations

from collections.abc import Collection, Iterable
from datetime import date, datetime, timedelta
from enum import StrEnum

import pandas as pd

from motorx7.dominio import ErrorValidacion, Escenario, Intervalo, Requisito, TipoRecurso
from motorx7.escenarios.generador import HABILIDADES, MANANA, TARDE, dias_habiles, turno

ETIQUETAS_TIPO = {TipoRecurso.HUMANO: "Mecánico o persona", TipoRecurso.EQUIPO: "Equipo",
                  TipoRecurso.UNIDAD: "Bahía o espacio"}
HABILIDADES_SUGERIDAS = {TipoRecurso.HUMANO: HABILIDADES,
                         TipoRecurso.EQUIPO: ("elevación", "escaneo", "alineación 3d"),
                         TipoRecurso.UNIDAD: ("servicio general", "inspección")}


class Horario(StrEnum):
    COMPLETO = "Lunes a viernes, de 8 a 12 y de 1 a 5"
    MANANAS = "Lunes a viernes, solo mañanas (8 a 12)"
    TARDES = "Lunes a viernes, solo tardes (1 a 5)"
    PERSONALIZADO = "Personalizado"


_TURNOS = {Horario.COMPLETO: (MANANA, TARDE), Horario.MANANAS: (MANANA,), Horario.TARDES: (TARDE,)}


def intervalos_de(horario: Horario, horizonte: Intervalo) -> tuple[Intervalo, ...]:
    """Intervalos de un horario predefinido en los días hábiles del horizonte."""
    dias = (horizonte.inicio.date() + timedelta(days=n)
            for n in range((horizonte.fin.date() - horizonte.inicio.date()).days + 1))
    return tuple(turno(dia, horas) for dia in dias if dia.weekday() < 5 for horas in _TURNOS[horario])


def horario_de(intervalos: Iterable[Intervalo], horizonte: Intervalo) -> Horario:
    """Reconoce si una disponibilidad coincide con un horario predefinido."""
    actuales = tuple(intervalos)
    return next((h for h in _TURNOS if intervalos_de(h, horizonte) == actuales), Horario.PERSONALIZADO)


def horizonte_semanal(inicio: date, dias: int) -> Intervalo:
    """Horizonte de «dias» días hábiles a partir de la fecha indicada."""
    if dias < 1:
        raise ErrorValidacion("días", "debe ser mayor o igual a 1")
    fechas = dias_habiles(dias, inicio)
    return Intervalo(datetime.combine(fechas[0], MANANA[0]), datetime.combine(fechas[-1], TARDE[1]))


def siguiente_id(prefijo: str, existentes: Collection[str]) -> str:
    """Primer identificador libre después del mayor: R001, R002..."""
    numeros = [int(i[len(prefijo):]) for i in existentes
               if i.startswith(prefijo) and i[len(prefijo):].isdecimal()]
    return f"{prefijo}{max(numeros, default=0) + 1:03d}"


def habilidades_conocidas(escenario: Escenario, tipo: TipoRecurso) -> list[str]:
    """Habilidades sugeridas, más las que ya usan los recursos y actividades del escenario."""
    de_recursos = {h for r in escenario.recursos.values() if r.tipo is tipo for h in r.habilidades}
    de_actividades = {h for a in escenario.actividades.values() for q in a.requisitos if q.tipo is tipo
                      for h in q.habilidades}
    return sorted(de_recursos | de_actividades | set(HABILIDADES_SUGERIDAS[tipo]))


def requisitos_sin_recurso(escenario: Escenario, requisitos: Iterable[Requisito]) -> list[Requisito]:
    """Requisitos que hoy no puede cubrir la cantidad de recursos activos."""
    activos = escenario.recursos_activos()
    return [q for q in requisitos if sum(map(q.acepta, activos)) < q.cantidad]


def tabla_de_intervalos(intervalos: Iterable[Intervalo]) -> pd.DataFrame:
    return pd.DataFrame([{"Inicio": i.inicio, "Fin": i.fin} for i in intervalos], columns=["Inicio", "Fin"])


def intervalo_de_fila(fila: dict) -> Intervalo:
    if pd.isna(fila["Inicio"]) or pd.isna(fila["Fin"]):
        raise ErrorValidacion("horario", "hay una fila sin inicio o sin fin")
    return Intervalo(pd.Timestamp(fila["Inicio"]).to_pydatetime(), pd.Timestamp(fila["Fin"]).to_pydatetime())


def leer_lista(texto: str) -> list[str]:
    return [parte.strip() for parte in texto.split(",") if parte.strip()]
