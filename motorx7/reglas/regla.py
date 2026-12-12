"""La clase Regla: una restricción dura escrita de forma declarativa."""

from __future__ import annotations

from collections.abc import Callable

from motorx7.dominio import Escenario, Incidencia, Planificacion

# Una condición recibe el escenario y el plan, y devuelve las violaciones que encuentre.
Condicion = Callable[[Escenario, Planificacion], list[Incidencia]]


class Regla:
    """Dice CUÁNDO hay violación, no en qué orden se revisa el plan."""

    def __init__(self, codigo: str, nombre: str, cuando_hay_violacion: str, condicion: Condicion) -> None:
        self.codigo = codigo
        self.nombre = nombre
        self.cuando_hay_violacion = cuando_hay_violacion  # explicación en palabras
        self.condicion = condicion

    def evaluar(self, escenario: Escenario, plan: Planificacion) -> list[Incidencia]:
        return self.condicion(escenario, plan)
