"""Las nueve restricciones duras del enunciado, cada una como regla independiente."""

from __future__ import annotations

from collections.abc import Callable, Iterable, Iterator
from datetime import datetime

from motorx7.dominio import EstadoActividad, Incidencia, Intervalo, emparejar

from .base import BaseHechos, Regla, ReglaDeclarativa

Consulta = Callable[[BaseHechos], Iterable[Incidencia]]
_REGLAS: list[Regla] = []


def regla(codigo: str, nombre: str, clausula: str) -> Callable[[Consulta], Consulta]:
    """Decorador que registra una consulta como restricción obligatoria."""
    def registrar(consulta: Consulta) -> Consulta:
        _REGLAS.append(ReglaDeclarativa(codigo, nombre, clausula, consulta))
        return consulta
    return registrar


def reglas_obligatorias() -> tuple[Regla, ...]:
    return tuple(_REGLAS)


@regla("R01", "Integridad de referencias",
       "violacion(S) :- asignada(S, A), usa(S, R), (\\+ actividad(A) ; \\+ recurso(R)).")
def integridad(h: BaseHechos) -> Iterator[Incidencia]:
    yield from (Incidencia("R01", f"La actividad {s.actividad_id} no existe", s.actividad_id)
                for s in h.asignaciones if s.actividad_id not in h.actividades)
    yield from (Incidencia("R01", f"El recurso {r} no existe", s.actividad_id, r)
                for s in h.asignaciones for r in s.recursos if r not in h.recursos)


@regla("R02", "Recurso activo", "violacion(S, R) :- usa(S, R), recurso(R), \\+ activo(R).")
def recurso_activo(h: BaseHechos) -> Iterator[Incidencia]:
    return (Incidencia("R02", f"{r.id} está inactivo", s.actividad_id, r.id)
            for s, r in h.usos() if not r.activo)


@regla("R03", "Habilidades compatibles",
       "violacion(S, R) :- usa(S, R), asignada(S, A), \\+ (requiere(A, Q), acepta(Q, R)).")
def compatibilidad(h: BaseHechos) -> Iterator[Incidencia]:
    return (Incidencia("R03", f"{r.id} no cumple ningún requisito de {s.actividad_id}", s.actividad_id, r.id,
                       {"tipo": str(r.tipo), "habilidades": sorted(r.habilidades),
                        "requisitos": [str(q) for q in h.actividades[s.actividad_id].requisitos]})
            for s, r in h.usos()
            if s.actividad_id in h.actividades
            and not any(q.acepta(r) for q in h.actividades[s.actividad_id].requisitos))


@regla("R04", "Disponibilidad completa",
       "violacion(S, R) :- usa(S, R), intervalo(S, I), \\+ (disponible(R, D), contiene(D, I)).")
def disponibilidad(h: BaseHechos) -> Iterator[Incidencia]:
    return (Incidencia("R04", f"{r.id} no está disponible durante todo {s.intervalo}", s.actividad_id, r.id,
                       {"intervalo": str(s.intervalo)})
            for s, r in h.usos() if not r.cubre(s.inicio, s.fin))


@regla("R05", "Capacidad simultánea",
       "violacion(R, T) :- capacidad(R, C), cuenta(S, (usa(S, R), ocurre(S, T)), N), N > C.")
def capacidad(h: BaseHechos) -> Iterator[Incidencia]:
    for recurso_id, usos in h.por_recurso.items():
        recurso = h.recursos.get(recurso_id)
        if recurso is None or len(usos) <= recurso.capacidad:
            continue
        tramos = _sobrecargas([(s.inicio, s.fin, s.actividad_id) for s in usos], recurso.capacidad)
        for tramo, actividades in tramos:
            yield Incidencia(
                "R05",
                f"{recurso_id} (capacidad {recurso.capacidad}) atiende {len(actividades)} actividades "
                f"en {tramo}: {', '.join(actividades)}",
                actividades[0], recurso_id,
                {"actividades": list(actividades), "superposicion": str(tramo)})


def _sobrecargas(usos: list[tuple[datetime, datetime, str]],
                 limite: int) -> Iterator[tuple[Intervalo, tuple[str, ...]]]:
    """Barrido temporal: devuelve cada tramo en que se supera la capacidad."""
    # En un mismo instante se procesan antes los fines (0) que los inicios (1).
    eventos = sorted([(inicio, 1, n) for n, (inicio, _, _) in enumerate(usos)]
                     + [(fin, 0, n) for n, (_, fin, _) in enumerate(usos)])
    vigentes: set[int] = set()
    anterior = eventos[0][0]
    for instante, es_inicio, numero in eventos:
        if len(vigentes) > limite and anterior < instante:
            yield Intervalo(anterior, instante), tuple(sorted(usos[n][2] for n in vigentes))
        if es_inicio:
            vigentes.add(numero)
        else:
            vigentes.discard(numero)
        anterior = instante


@regla("R06", "Cantidad de recursos",
       "violacion(S) :- asignada(S, A), plazas(A, P), recursos(S, Rs), \\+ emparejamiento_perfecto(P, Rs).")
def cantidad(h: BaseHechos) -> Iterator[Incidencia]:
    for s, a in h.asignadas():
        plazas = a.plazas
        distintos = [h.recursos[r] for r in dict.fromkeys(s.recursos) if r in h.recursos]
        completo = len(distintos) == len(plazas) and emparejar(
            [[r.id for r in distintos if q.acepta(r)] for q in plazas]) is not None
        if not completo:
            yield Incidencia("R06", f"{a.id} no recibió exactamente los recursos exigidos", a.id, None,
                             {"requeridos": [str(q) for q in a.requisitos], "asignados": list(s.recursos)})


@regla("R07", "Dependencias terminadas",
       "violacion(S, D) :- asignada(S, A), depende(A, D), \\+ completada(D), "
       "\\+ (asignada(S2, D), fin(S2, F), inicio(S, I), F =< I).")
def dependencias(h: BaseHechos) -> Iterator[Incidencia]:
    for s, a in h.asignadas():
        for previa in sorted(a.dependencias):
            if h.actividades[previa].estado is EstadoActividad.COMPLETADA:
                continue
            planes = h.por_actividad.get(previa, ())
            if not planes:
                yield Incidencia("R07", f"{a.id} depende de {previa}, que no está planificada ni completada",
                                 a.id, None, {"dependencia": previa})
            elif (fin := max(p.fin for p in planes)) > s.inicio:
                yield Incidencia("R07", f"{a.id} inicia {s.inicio:%d/%m %H:%M}, antes de que termine {previa} "
                                        f"({fin:%d/%m %H:%M})", a.id, None, {"dependencia": previa})


@regla("R08", "Inicio permitido",
       "violacion(S) :- asignada(S, A), inicio(S, I), inicio_permitido(A, M), I < M.")
def inicio_permitido(h: BaseHechos) -> Iterator[Incidencia]:
    return (Incidencia("R08", f"{a.id} inicia antes de {a.inicio_permitido:%d/%m %H:%M}", a.id, None,
                       {"inicio": f"{s.inicio:%d/%m %H:%M}"})
            for s, a in h.asignadas() if s.inicio < a.inicio_permitido)


@regla("R09", "Ausencia de conflictos de asignación",
       "violacion(A) :- actividad(A), (asignada_dos_veces(A) ; recurso_repetido(A) ; "
       "duracion_distinta(A) ; \\+ planificable(A)).")
def conflictos(h: BaseHechos) -> Iterator[Incidencia]:
    yield from (Incidencia("R09", f"{a} está asignada {len(planes)} veces", a)
                for a, planes in h.por_actividad.items() if len(planes) > 1)
    for s, a in h.asignadas():
        repetidos = sorted({r for r in s.recursos if s.recursos.count(r) > 1})
        if repetidos:
            yield Incidencia("R09", f"{a.id} repite recursos: {', '.join(repetidos)}", a.id, repetidos[0])
        if s.intervalo.minutos != a.duracion:
            yield Incidencia("R09", f"{a.id} dura {a.duracion} min y se le reservaron {s.intervalo.minutos}", a.id)
        if a.estado in (EstadoActividad.COMPLETADA, EstadoActividad.CANCELADA):
            yield Incidencia("R09", f"{a.id} está {a.estado} y no debe planificarse", a.id)
