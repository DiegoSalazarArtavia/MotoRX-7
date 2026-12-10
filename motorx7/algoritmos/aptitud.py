"""Función de aptitud (se maximiza).

Para cada actividad i pendiente de planificar, con p_i = peso de su prioridad:

    F = 1 - ( wA * A + wR * R + wC * C ) / (wA + wR + wC)

    A = suma p_i * [i sin asignar]           / suma p_i
    R = suma p_i * (1 si sin asignar, si no min(1, retraso_i / horizonte)) / suma p_i
    C = suma (tope_i si sin asignar, si no costo_i) / suma tope_i

«tope_i» es el costo de i con sus recursos compatibles más caros. Una actividad sin
asignar recibe el peor valor posible en los tres términos, de modo que, si el resto del
plan no cambia, asignarla nunca empeora F: no se puede aparentar ahorro omitiendo trabajo.

Un plan con violaciones duras no se puntúa con la fórmula: recibe -(cantidad de
violaciones), siempre menor que cualquier plan factible (0 <= F <= 1).
"""

from __future__ import annotations

import math
from dataclasses import dataclass

from motorx7.dominio import ErrorValidacion, Escenario, Informe, Planificacion


@dataclass(frozen=True, slots=True)
class Pesos:
    asignacion: float = 0.60
    retraso: float = 0.25
    costo: float = 0.15

    def __post_init__(self) -> None:
        valores = (self.asignacion, self.retraso, self.costo)
        if any(not math.isfinite(v) or v < 0 for v in valores):
            raise ErrorValidacion("pesos", "deben ser números mayores o iguales a 0")
        if self.asignacion == 0:
            raise ErrorValidacion("pesos", "el peso de asignación debe ser mayor que 0")


class FuncionAptitud:
    """Precalcula los valores de referencia del escenario, que no cambian entre individuos."""

    def __init__(self, escenario: Escenario, pesos: Pesos = Pesos()) -> None:
        self._escenario = escenario
        self._pesos = pesos
        self._horizonte = escenario.horizonte.minutos
        activos = escenario.recursos_activos()
        mas_caro = max((r.costo_hora for r in activos), default=0.0)
        self._prioridad: dict[str, int] = {}
        self._tope: dict[str, float] = {}
        for a in escenario.actividades_pendientes():
            self._prioridad[a.id] = a.prioridad.peso
            tarifas = (max((r.costo_hora for r in activos if q.acepta(r)), default=mas_caro) for q in a.plazas)
            self._tope[a.id] = sum(tarifas) * a.duracion / 60
        self._total_prioridad = sum(self._prioridad.values())
        self._total_tope = sum(self._tope.values())

    def __call__(self, plan: Planificacion, informe: Informe) -> float:
        if not informe.factible:
            return -float(len(informe.incidencias))
        if not self._total_prioridad:
            return 1.0
        recursos = self._escenario.recursos
        retrasos = {r.actividad_id: r.minutos for r in informe.retrasos}
        sin_asignar = float(self._total_prioridad)
        retraso = float(self._total_prioridad)
        costo = self._total_tope
        for s in plan.asignaciones:
            peso = self._prioridad.get(s.actividad_id)
            if peso is None:
                continue
            sin_asignar -= peso
            retraso -= peso * (1 - min(1.0, retrasos.get(s.actividad_id, 0) / self._horizonte))
            costo -= self._tope[s.actividad_id] - sum(
                recursos[r].costo_de(s.intervalo.minutos) for r in s.recursos)
        w = self._pesos
        penalizacion = (w.asignacion * sin_asignar / self._total_prioridad
                        + w.retraso * retraso / self._total_prioridad
                        + w.costo * (costo / self._total_tope if self._total_tope else 0.0))
        return min(1.0, max(0.0, 1 - penalizacion / (w.asignacion + w.retraso + w.costo)))
