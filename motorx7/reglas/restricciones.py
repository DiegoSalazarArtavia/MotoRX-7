"""Las nueve restricciones duras del enunciado (RF-03). Cada una es una función independiente."""

from __future__ import annotations

from motorx7.dominio import EstadoActividad, Escenario, Incidencia, Intervalo, Planificacion

from .regla import Regla


def _usos(e: Escenario, plan: Planificacion):
    """Pares (asignación, recurso) de los recursos que sí existen."""
    return [(s, e.recurso(r)) for s in plan.asignaciones for r in s.recursos if e.existe_recurso(r)]


def _con_actividad(e: Escenario, plan: Planificacion):
    """Pares (asignación, actividad) de las actividades que sí existen."""
    return [(s, e.actividad(s.actividad_id)) for s in plan.asignaciones if e.existe_actividad(s.actividad_id)]


def r01_referencias(e: Escenario, plan: Planificacion) -> list[Incidencia]:
    malas = [Incidencia("R01", f"La actividad {s.actividad_id} no existe", s.actividad_id)
             for s in plan.asignaciones if not e.existe_actividad(s.actividad_id)]
    malas += [Incidencia("R01", f"El recurso {r} no existe", s.actividad_id, r)
              for s in plan.asignaciones for r in s.recursos if not e.existe_recurso(r)]
    return malas


def r02_activo(e: Escenario, plan: Planificacion) -> list[Incidencia]:
    return [Incidencia("R02", f"{r.id} está inactivo", s.actividad_id, r.id)
            for s, r in _usos(e, plan) if not r.activo]


def r03_habilidades(e: Escenario, plan: Planificacion) -> list[Incidencia]:
    return [Incidencia("R03", f"{r.id} no cumple ningún requisito de {s.actividad_id}", s.actividad_id, r.id,
                       {"habilidades del recurso": sorted(r.habilidades)})
            for s, r in _usos(e, plan)
            if e.existe_actividad(s.actividad_id)
            and not any(q.acepta(r) for q in e.actividad(s.actividad_id).requisitos)]


def r04_disponibilidad(e: Escenario, plan: Planificacion) -> list[Incidencia]:
    return [Incidencia("R04", f"{r.id} no está disponible durante todo {s.intervalo}", s.actividad_id, r.id)
            for s, r in _usos(e, plan) if not r.esta_disponible(s.intervalo)]


def r05_capacidad(e: Escenario, plan: Planificacion) -> list[Incidencia]:
    """En cada hora en que empieza un trabajo, cuenta cuántos trabajos usan el recurso a esa hora."""
    resultado = []
    ya_reportados = set()
    for recurso in e.recursos():
        usos = [s for s in plan.asignaciones if recurso.id in s.recursos]
        for s in usos:
            a_esa_hora = [o for o in usos if o.inicio <= s.inicio < o.fin]
            if len(a_esa_hora) > recurso.capacidad:
                ids = sorted(o.actividad_id for o in a_esa_hora)
                clave = (recurso.id, tuple(ids))
                if clave in ya_reportados:
                    continue
                ya_reportados.add(clave)
                tramo = Intervalo(s.inicio, min(o.fin for o in a_esa_hora))
                resultado.append(Incidencia(
                    "R05", f"{recurso.id} (capacidad {recurso.capacidad}) tiene {len(ids)} actividades "
                           f"en {tramo}: {', '.join(ids)}",
                    ids[0], recurso.id, {"actividades": ids, "tramo": str(tramo)}))
    return resultado


def r06_cantidad(e: Escenario, plan: Planificacion) -> list[Incidencia]:
    resultado = []
    for s, a in _con_actividad(e, plan):
        recursos = [e.recurso(r) for r in set(s.recursos) if e.existe_recurso(r)]
        cubre_todo = all(sum(1 for r in recursos if q.acepta(r)) >= q.cantidad for q in a.requisitos)
        if len(recursos) != a.cantidad_recursos or not cubre_todo:
            resultado.append(Incidencia("R06", f"{a.id} necesita {a.cantidad_recursos} recurso(s) y "
                                               f"recibió {len(s.recursos)} o no cubren lo pedido", a.id))
    return resultado


def r07_dependencias(e: Escenario, plan: Planificacion) -> list[Incidencia]:
    fines = {s.actividad_id: s.fin for s in plan.asignaciones}
    resultado = []
    for s, a in _con_actividad(e, plan):
        for d in sorted(a.dependencias):
            if e.existe_actividad(d) and e.actividad(d).estado == EstadoActividad.COMPLETADA:
                continue
            if d not in fines:
                resultado.append(Incidencia("R07", f"{a.id} depende de {d}, que no está planificada", a.id))
            elif fines[d] > s.inicio:
                resultado.append(Incidencia("R07", f"{a.id} empieza antes de que termine {d}", a.id))
    return resultado


def r08_inicio(e: Escenario, plan: Planificacion) -> list[Incidencia]:
    return [Incidencia("R08", f"{a.id} empieza antes de su inicio permitido", a.id)
            for s, a in _con_actividad(e, plan) if s.inicio < a.inicio_permitido]


def r09_conflictos(e: Escenario, plan: Planificacion) -> list[Incidencia]:
    resultado = []
    ids = [s.actividad_id for s in plan.asignaciones]
    for repetida in sorted({i for i in ids if ids.count(i) > 1}):
        resultado.append(Incidencia("R09", f"{repetida} está asignada más de una vez", repetida))
    for s, a in _con_actividad(e, plan):
        if len(set(s.recursos)) != len(s.recursos):
            resultado.append(Incidencia("R09", f"{a.id} tiene un recurso repetido", a.id))
        if s.intervalo.minutos != a.duracion:
            resultado.append(Incidencia("R09", f"{a.id} dura {a.duracion} min y se le dieron "
                                               f"{s.intervalo.minutos}", a.id))
        if a.estado in (EstadoActividad.COMPLETADA, EstadoActividad.CANCELADA):
            resultado.append(Incidencia("R09", f"{a.id} está {a.estado.value} y no se debe planificar", a.id))
    return resultado


def reglas_obligatorias() -> list[Regla]:
    return [
        Regla("R01", "Integridad de referencias", "la actividad o el recurso no existen", r01_referencias),
        Regla("R02", "Recurso activo", "se usa un recurso inactivo", r02_activo),
        Regla("R03", "Habilidades compatibles", "el recurso no cumple ningún requisito", r03_habilidades),
        Regla("R04", "Disponibilidad completa", "el recurso no trabaja durante todo el horario", r04_disponibilidad),
        Regla("R05", "Capacidad simultánea", "el recurso tiene más trabajos a la vez que su capacidad",
              r05_capacidad),
        Regla("R06", "Cantidad de recursos", "faltan o sobran recursos", r06_cantidad),
        Regla("R07", "Dependencias terminadas", "empieza antes de que termine una actividad previa",
              r07_dependencias),
        Regla("R08", "Inicio permitido", "empieza antes de su inicio permitido", r08_inicio),
        Regla("R09", "Sin conflictos", "asignada dos veces, recurso repetido, duración distinta o "
                                       "actividad completada/cancelada", r09_conflictos),
    ]
