"""Conversión entre el texto de los formularios y los objetos del dominio (sin Streamlit)."""

from __future__ import annotations

from collections.abc import Iterable
from datetime import datetime

from motorx7.dominio import ErrorValidacion, Intervalo, Requisito

FORMATO = "%Y-%m-%d %H:%M"


def leer_fecha(texto: str, campo: str) -> datetime:
    try:
        return datetime.strptime(texto.strip(), FORMATO)
    except ValueError:
        raise ErrorValidacion(campo, f"«{texto.strip()}» no tiene el formato AAAA-MM-DD HH:MM") from None


def leer_lista(texto: str) -> list[str]:
    return [parte.strip() for parte in texto.split(",") if parte.strip()]


def leer_disponibilidad(texto: str) -> tuple[Intervalo, ...]:
    """Una línea por intervalo: 2027-01-11 08:00 a 2027-01-11 12:00"""
    intervalos = []
    for linea in filter(str.strip, texto.splitlines()):
        partes = linea.split(" a ")
        if len(partes) != 2:
            raise ErrorValidacion("disponibilidad", f"use «inicio a fin» en la línea «{linea.strip()}»")
        intervalos.append(Intervalo(*(leer_fecha(p, "disponibilidad") for p in partes)))
    return tuple(intervalos)


def escribir_disponibilidad(intervalos: Iterable[Intervalo]) -> str:
    return "\n".join(f"{i.inicio:{FORMATO}} a {i.fin:{FORMATO}}" for i in intervalos)


def leer_requisitos(texto: str) -> tuple[Requisito, ...]:
    """Una línea por requisito: tipo | habilidad, habilidad | cantidad"""
    requisitos = []
    for linea in filter(str.strip, texto.splitlines()):
        partes = [p.strip() for p in linea.split("|")]
        if len(partes) != 3 or not partes[2].lstrip("-").isdecimal():
            raise ErrorValidacion("requisitos", f"use «tipo | habilidades | cantidad» en «{linea.strip()}»")
        requisitos.append(Requisito(partes[0], leer_lista(partes[1]), int(partes[2])))
    return tuple(requisitos)


def escribir_requisitos(requisitos: Iterable[Requisito]) -> str:
    return "\n".join(f"{q.tipo} | {', '.join(sorted(q.habilidades))} | {q.cantidad}" for q in requisitos)
