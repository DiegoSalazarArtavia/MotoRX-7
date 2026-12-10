"""Excepciones específicas del sistema. Todas heredan de ErrorMotoRX7."""

from __future__ import annotations

from collections.abc import Sequence


class ErrorMotoRX7(Exception):
    """Raíz de los errores controlados: la interfaz solo necesita capturar esta clase."""


class ErrorValidacion(ErrorMotoRX7):
    """Un campo no cumple una invariante del dominio."""

    def __init__(self, campo: str, motivo: str) -> None:
        super().__init__(f"{campo}: {motivo}")
        self.campo = campo
        self.motivo = motivo


class ErrorIdDuplicado(ErrorValidacion):
    def __init__(self, identificador: str) -> None:
        super().__init__("id", f"ID duplicado ({identificador})")


class ErrorReferencia(ErrorValidacion):
    """Se menciona un recurso o actividad que no existe."""


class ErrorCicloDependencias(ErrorValidacion):
    def __init__(self, cadena: Sequence[str]) -> None:
        super().__init__("dependencias", "se forma un ciclo: " + " → ".join(cadena))
        self.cadena = tuple(cadena)


class ErrorOperacion(ErrorMotoRX7):
    """La operación es incompatible con el estado actual."""


class ErrorEscenario(ErrorMotoRX7):
    """Un escenario cargado tiene uno o más errores; no se carga parcialmente."""

    def __init__(self, errores: Sequence[str]) -> None:
        super().__init__("Escenario inválido:\n- " + "\n- ".join(errores))
        self.errores = tuple(errores)


class ErrorPersistencia(ErrorMotoRX7):
    """Archivo o base de datos inaccesible, corrupto o con formato desconocido."""
