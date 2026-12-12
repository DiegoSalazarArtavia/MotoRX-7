"""Función de aptitud: una nota de 0 a 1 para cada plan. Más alta es mejor.

    aptitud = 1 - (0.60 * A + 0.25 * R + 0.15 * C)

    A = parte de las actividades que quedó sin asignar (pesada por prioridad)
    R = parte de retraso (pesada por prioridad)
    C = costo del plan dividido entre el costo más alto posible

Una actividad sin asignar cuenta como el peor caso en las tres partes: no asignada,
con el retraso máximo y con el costo máximo. Así nunca conviene dejar trabajo sin hacer.

Un plan que rompe reglas duras recibe una nota negativa: menos la cantidad de violaciones.
"""

from __future__ import annotations

from motorx7.dominio import Actividad, Escenario, Informe, Planificacion

PESO_ASIGNACION = 0.60
PESO_RETRASO = 0.25
PESO_COSTO = 0.15


def costo_maximo(escenario: Escenario, actividad: Actividad) -> float:
    """Lo más caro que podría costar la actividad: con los recursos compatibles más caros."""
    total = 0.0
    for requisito in actividad.requisitos:
        tarifas = [r.costo_hora for r in escenario.recursos_activos() if requisito.acepta(r)]
        total += requisito.cantidad * max(tarifas, default=0) * actividad.duracion / 60
    return total


def calcular_aptitud(escenario: Escenario, plan: Planificacion, informe: Informe) -> float:
    if not informe.factible:
        return -len(informe.incidencias)
    actividades = escenario.actividades_pendientes()
    if not actividades:
        return 1.0
    asignadas = {s.actividad_id: s for s in plan.asignaciones}
    retrasos = {r.actividad_id: r.minutos for r in informe.retrasos}
    horizonte = escenario.horizonte.minutos

    peso_total = sum(a.prioridad.peso for a in actividades)
    sin_asignar = retraso = costo = costo_tope = 0.0
    for a in actividades:
        peso = a.prioridad.peso
        tope = costo_maximo(escenario, a)
        costo_tope += tope
        if a.id not in asignadas:
            sin_asignar += peso
            retraso += peso
            costo += tope
        else:
            s = asignadas[a.id]
            retraso += peso * min(1, retrasos.get(a.id, 0) / horizonte)
            costo += sum(escenario.recurso(r).costo(s.intervalo.minutos) for r in s.recursos)

    a_parte = sin_asignar / peso_total
    r_parte = retraso / peso_total
    c_parte = costo / costo_tope if costo_tope else 0
    return 1 - (PESO_ASIGNACION * a_parte + PESO_RETRASO * r_parte + PESO_COSTO * c_parte)
