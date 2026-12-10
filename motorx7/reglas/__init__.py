"""Motor lógico/declarativo. Depende únicamente del dominio."""

from .base import BaseHechos, Regla, ReglaDeclarativa
from .motor import MotorReglas, calcular_retrasos
from .restricciones import reglas_obligatorias

__all__ = ["BaseHechos", "MotorReglas", "Regla", "ReglaDeclarativa", "calcular_retrasos", "reglas_obligatorias"]
