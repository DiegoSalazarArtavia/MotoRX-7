"""Métricas de una ejecución y comparación entre dos ejecuciones (RF-09)."""

from __future__ import annotations

from dataclasses import dataclass

from motorx7.dominio import Ejecucion, Escenario, Informe, Metricas, Planificacion

from .transformaciones import costo_del_plan, utilizacion


def calcular_metricas(escenario: Escenario, plan: Planificacion, informe: Informe,
                      aptitud: float, tiempo: float) -> Metricas:
    return Metricas(
        asignadas=len(plan.asignaciones),
        pendientes=len(plan.pendientes),
        costo=round(costo_del_plan(escenario, plan), 2),
        retraso=sum(r.minutos for r in informe.retrasos),
        recursos_usados=len({r for s in plan.asignaciones for r in s.recursos}),
        utilizacion=utilizacion(escenario, plan),
        violaciones=len(informe.incidencias),
        tiempo=tiempo,
        aptitud=aptitud,
        factible=informe.factible,
    )


@dataclass
class Fila:
    metrica: str
    primera: float
    segunda: float
    diferencia: float
    porcentaje: float | None  # None si no se puede dividir entre 0
    resultado: str  # mejoró, empeoró, no cambió o solo informa


# (atributo, nombre, 1 si más es mejor, -1 si menos es mejor, 0 si solo informa)
METRICAS = [
    ("asignadas", "Actividades asignadas", 1),
    ("pendientes", "Actividades pendientes", -1),
    ("costo", "Costo (₡)", -1),
    ("retraso", "Retraso (min)", -1),
    ("recursos_usados", "Recursos usados", 0),
    ("utilizacion", "Utilización", 0),
    ("violaciones", "Violaciones", -1),
    ("tiempo", "Tiempo (s)", -1),
    ("aptitud", "Aptitud", 1),
]


def _resultado(diferencia: float, sentido: int) -> str:
    if sentido == 0:
        return "solo informa"
    if abs(diferencia) < 1e-9:
        return "no cambió"
    return "mejoró" if diferencia * sentido > 0 else "empeoró"


def comparar(primera: Ejecucion, segunda: Ejecucion) -> tuple[list[Fila], str]:
    """Devuelve la tabla de diferencias (segunda menos primera) y una conclusión en palabras."""
    if primera.escenario.nombre != segunda.escenario.nombre:
        return [], "Las ejecuciones son de escenarios distintos: la comparación no es válida."
    filas = []
    for atributo, nombre, sentido in METRICAS:
        a = getattr(primera.metricas, atributo)
        b = getattr(segunda.metricas, atributo)
        porcentaje = (b - a) / abs(a) * 100 if a else None
        filas.append(Fila(nombre, a, b, b - a, porcentaje, _resultado(b - a, sentido)))
    return filas, _conclusion(primera.metricas, segunda.metricas)


def _conclusion(a: Metricas, b: Metricas) -> str:
    if not b.factible:
        return "La segunda ejecución NO es factible: no se puede usar."
    if abs(b.aptitud - a.aptitud) < 1e-9:
        frases = ["No hubo mejora: la aptitud es la misma."]
    elif b.aptitud > a.aptitud:
        frases = [f"La aptitud mejoró de {a.aptitud:.4f} a {b.aptitud:.4f}."]
    else:
        frases = [f"La aptitud empeoró de {a.aptitud:.4f} a {b.aptitud:.4f}."]
    if a.costo and b.costo != a.costo:
        cambio = "bajó" if b.costo < a.costo else "subió"
        frases.append(f"El costo {cambio} ₡{abs(b.costo - a.costo):,.0f} ({abs(b.costo - a.costo) / a.costo:.1%}).")
    if b.asignadas != a.asignadas:
        frases.append(f"Asignó {b.asignadas} actividades contra {a.asignadas}.")
    if b.retraso != a.retraso:
        cambio = "bajó" if b.retraso < a.retraso else "subió"
        frases.append(f"El retraso {cambio} de {a.retraso} a {b.retraso} minutos.")
    if b.costo < a.costo and (b.asignadas < a.asignadas or b.retraso > a.retraso):
        frases.append("Pero el ahorro viene con menos actividades asignadas o más retraso: "
                      "no es mejor solo por costar menos.")
    return " ".join(frases)
