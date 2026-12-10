"""Intervalos semiabiertos [inicio, fin) con resolución de un minuto."""

from __future__ import annotations

from collections.abc import Iterable
from dataclasses import dataclass
from datetime import datetime, timedelta

from .errores import ErrorValidacion


def validar_instante(valor: object, campo: str) -> datetime:
    if not isinstance(valor, datetime):
        raise ErrorValidacion(campo, "debe ser una fecha y hora")
    if valor.tzinfo is not None:
        raise ErrorValidacion(campo, "use hora local, sin zona horaria")
    if valor.second or valor.microsecond:
        raise ErrorValidacion(campo, "la resolución mínima es un minuto")
    return valor


def minutos_entre(inicio: datetime, fin: datetime) -> int:
    return (fin - inicio) // timedelta(minutes=1)


@dataclass(frozen=True, slots=True, order=True)
class Intervalo:
    inicio: datetime
    fin: datetime

    def __post_init__(self) -> None:
        validar_instante(self.inicio, "inicio")
        validar_instante(self.fin, "fin")
        if self.inicio >= self.fin:
            raise ErrorValidacion("intervalo", "el inicio debe ser anterior al fin")

    @property
    def minutos(self) -> int:
        return minutos_entre(self.inicio, self.fin)

    def contiene(self, inicio: datetime, fin: datetime) -> bool:
        return self.inicio <= inicio and fin <= self.fin

    def interseccion(self, otro: Intervalo) -> Intervalo | None:
        inicio, fin = max(self.inicio, otro.inicio), min(self.fin, otro.fin)
        return Intervalo(inicio, fin) if inicio < fin else None

    def __str__(self) -> str:
        mismo_dia = self.inicio.date() == self.fin.date()
        fin = f"{self.fin:%H:%M}" if mismo_dia else f"{self.fin:%d/%m %H:%M}"
        return f"{self.inicio:%d/%m %H:%M}–{fin}"


def normalizar(intervalos: Iterable[Intervalo]) -> tuple[Intervalo, ...]:
    """Ordena, une los contiguos (08–10 y 10–12) y rechaza los superpuestos."""
    resultado: list[Intervalo] = []
    for actual in sorted(intervalos):
        if resultado and actual.inicio < resultado[-1].fin:
            raise ErrorValidacion("disponibilidad", f"intervalos superpuestos: {resultado[-1]} y {actual}")
        if resultado and actual.inicio == resultado[-1].fin:
            resultado[-1] = Intervalo(resultado[-1].inicio, actual.fin)
        else:
            resultado.append(actual)
    return tuple(resultado)
