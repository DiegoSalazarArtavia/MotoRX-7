"""Métricas de una ejecución y comparación entre dos ejecuciones (funciones puras)."""

from __future__ import annotations

from dataclasses import dataclass

from motorx7.dominio import Escenario, Informe, Planificacion
from motorx7.dominio.ejecucion import Ejecucion, Metricas

from .transformaciones import costo_total, utilizacion_global


def calcular_metricas(escenario: Escenario, plan: Planificacion, informe: Informe, aptitud: float,
                      tiempo_s: float) -> Metricas:
    return Metricas(
        total=len(plan.asignaciones) + len(plan.pendientes),
        asignadas=len(plan.asignaciones),
        pendientes=len(plan.pendientes),
        costo=round(costo_total(escenario.recursos, plan.asignaciones), 2),
        retraso_min=sum(r.minutos for r in informe.retrasos),
        retrasadas=len(informe.retrasos),
        recursos_usados=len({r for s in plan.asignaciones for r in s.recursos}),
        utilizacion=utilizacion_global(escenario, plan.asignaciones),
        violaciones=informe.violaciones_por_regla(),
        aptitud=aptitud,
        factible=informe.factible,
        tiempo_s=tiempo_s)


@dataclass(frozen=True, slots=True)
class FilaComparacion:
    metrica: str
    primera: float
    segunda: float
    diferencia: float
    porcentaje: float | None  # None si la base es 0
    efecto: str  # mejoró, empeoró, no cambió, o "informativo"


@dataclass(frozen=True)
class Comparacion:
    filas: tuple[FilaComparacion, ...]
    advertencias: tuple[str, ...]
    conclusion: str

    @property
    def valida(self) -> bool:
        return not self.advertencias


# (atributo, etiqueta, sentido): +1 si más es mejor, -1 si menos es mejor, 0 si solo informa.
_METRICAS = (
    ("asignadas", "Actividades asignadas", 1), ("pendientes", "Actividades pendientes", -1),
    ("costo", "Costo (₡)", -1), ("retraso_min", "Retraso acumulado (min)", -1),
    ("retrasadas", "Actividades retrasadas", -1), ("recursos_usados", "Recursos utilizados", 0),
    ("utilizacion", "Utilización (%)", 0), ("violaciones", "Violaciones duras", -1),
    ("tiempo_s", "Tiempo de cómputo (s)", -1), ("aptitud", "Aptitud", 1),
)


def _valor(m: Metricas, atributo: str) -> float:
    if atributo == "violaciones":
        return sum(m.violaciones.values())
    return getattr(m, atributo) * (100 if atributo == "utilizacion" else 1)


def _efecto(diferencia: float, sentido: int) -> str:
    if not sentido:
        return "informativo"
    if abs(diferencia) < 1e-9:
        return "no cambió"
    return "mejoró" if diferencia * sentido > 0 else "empeoró"


def comparar(primera: Ejecucion, segunda: Ejecucion, mismo_escenario: bool) -> Comparacion:
    """Diferencias de «segunda» respecto a «primera»."""
    def fila(atributo: str, etiqueta: str, sentido: int) -> FilaComparacion:
        a, b = _valor(primera.metricas, atributo), _valor(segunda.metricas, atributo)
        return FilaComparacion(etiqueta, a, b, b - a, (b - a) / abs(a) * 100 if a else None, _efecto(b - a, sentido))

    advertencias = (
        *(() if mismo_escenario else ("Las ejecuciones usan escenarios distintos: la comparación no es válida",)),
        *(() if primera.parametros.get("pesos") == segunda.parametros.get("pesos")
          else ("Los pesos de aptitud son distintos: la comparación no es válida",)))
    return Comparacion(tuple(fila(*m) for m in _METRICAS), advertencias,
                       "Comparación no válida." if advertencias else _concluir(primera, segunda))


def _concluir(primera: Ejecucion, segunda: Ejecucion) -> str:
    a, b = primera.metricas, segunda.metricas
    nombre = segunda.algoritmo if segunda.algoritmo != primera.algoritmo else "La segunda ejecución"
    if a.factible != b.factible:
        return (f"Solo {'la segunda' if b.factible else 'la primera'} ejecución es FACTIBLE; "
                "la otra no puede aplicarse, sin importar su costo.")
    if not a.factible:
        return "Ninguna de las dos ejecuciones es FACTIBLE."
    diferencia = b.aptitud - a.aptitud
    if abs(diferencia) < 1e-9:
        frases = [f"{nombre}: la aptitud no cambió; no hubo mejora."]
    else:
        frases = [f"{nombre}: la aptitud {'mejoró' if diferencia > 0 else 'empeoró'} "
                  f"({a.aptitud:.4f} → {b.aptitud:.4f})."]
    if b.asignadas != a.asignadas:
        frases.append(f"Asigna {abs(b.asignadas - a.asignadas)} actividad(es) "
                      f"{'más' if b.asignadas > a.asignadas else 'menos'}.")
    if b.retraso_min != a.retraso_min:
        frases.append(f"El retraso acumulado {'sube' if b.retraso_min > a.retraso_min else 'baja'} "
                      f"{abs(b.retraso_min - a.retraso_min):,} min.")
    if b.costo != a.costo:
        porcentaje = f" ({abs(b.costo - a.costo) / a.costo:.1%})" if a.costo else ""
        frases.append(f"El costo {'sube' if b.costo > a.costo else 'baja'} "
                      f"₡{abs(b.costo - a.costo):,.0f}{porcentaje}.")
    if b.costo < a.costo and (b.asignadas < a.asignadas or b.retraso_min > a.retraso_min):
        frases.append("El ahorro se obtiene a cambio de menos actividades o más retraso: "
                      "no es mejor solo por costo.")
    return " ".join(frases)
