"""Convierte escenarios y ejecuciones a diccionarios (para JSON) y de vuelta."""

from __future__ import annotations

from datetime import datetime

from motorx7.dominio import (
    Actividad,
    Asignacion,
    Ejecucion,
    ErrorMotoRX7,
    ErrorPersistencia,
    Escenario,
    EstadoActividad,
    Incidencia,
    Informe,
    Intervalo,
    Metricas,
    Planificacion,
    Prioridad,
    Recurso,
    Requisito,
    Retraso,
    TipoRecurso,
    crear_recurso,
)


def _fecha(texto: str) -> datetime:
    return datetime.fromisoformat(texto)


def _intervalo_a_lista(i: Intervalo) -> list[str]:
    return [i.inicio.isoformat(), i.fin.isoformat()]


def _intervalo_de_lista(par: list[str]) -> Intervalo:
    return Intervalo(_fecha(par[0]), _fecha(par[1]))


# ----- Escenario -----

def recurso_a_dict(r: Recurso) -> dict:
    return {"id": r.id, "nombre": r.nombre, "tipo": r.tipo.value, "capacidad": r.capacidad,
            "costo_hora": r.costo_hora, "habilidades": sorted(r.habilidades),
            "disponibilidad": [_intervalo_a_lista(i) for i in r.disponibilidad], "activo": r.activo}


def recurso_de_dict(d: dict) -> Recurso:
    return crear_recurso(TipoRecurso(d["tipo"]), id=d["id"], nombre=d["nombre"], capacidad=d["capacidad"],
                         costo_hora=d["costo_hora"], habilidades=set(d["habilidades"]),
                         disponibilidad=[_intervalo_de_lista(i) for i in d["disponibilidad"]],
                         activo=d["activo"])


def actividad_a_dict(a: Actividad) -> dict:
    return {"id": a.id, "descripcion": a.descripcion, "duracion": a.duracion, "prioridad": a.prioridad.value,
            "inicio_permitido": a.inicio_permitido.isoformat(), "fecha_limite": a.fecha_limite.isoformat(),
            "requisitos": [{"tipo": q.tipo.value, "habilidades": sorted(q.habilidades), "cantidad": q.cantidad}
                           for q in a.requisitos],
            "dependencias": sorted(a.dependencias), "estado": a.estado.value}


def actividad_de_dict(d: dict) -> Actividad:
    return Actividad(d["id"], d["descripcion"], d["duracion"], Prioridad(d["prioridad"]),
                     _fecha(d["inicio_permitido"]), _fecha(d["fecha_limite"]),
                     [Requisito(TipoRecurso(q["tipo"]), set(q["habilidades"]), q["cantidad"])
                      for q in d["requisitos"]],
                     set(d["dependencias"]), EstadoActividad(d["estado"]))


def escenario_a_dict(e: Escenario) -> dict:
    return {"nombre": e.nombre, "semilla": e.semilla, "horizonte": _intervalo_a_lista(e.horizonte),
            "recursos": [recurso_a_dict(r) for r in e.recursos()],
            "actividades": [actividad_a_dict(a) for a in e.actividades()]}


def escenario_de_dict(d: dict) -> Escenario:
    """Lee todo el escenario. Si algo está mal, junta todos los errores y no carga nada."""
    errores: list[str] = []
    try:
        escenario = Escenario(d["nombre"], _intervalo_de_lista(d["horizonte"]), d.get("semilla"))
    except (KeyError, TypeError, ValueError, ErrorMotoRX7) as error:
        raise ErrorPersistencia(f"El archivo no tiene el formato de un escenario: {error}") from error
    for datos in d.get("recursos", []):
        try:
            escenario.agregar_recurso(recurso_de_dict(datos))
        except (KeyError, TypeError, ValueError, ErrorMotoRX7) as error:
            errores.append(f"recurso {datos.get('id', '?')}: {error}")
    actividades = []
    for datos in d.get("actividades", []):
        try:
            actividades.append(actividad_de_dict(datos))
        except (KeyError, TypeError, ValueError, ErrorMotoRX7) as error:
            errores.append(f"actividad {datos.get('id', '?')}: {error}")
    # Se agregan primero las que no esperan a otras, para que sus dependencias ya existan.
    while actividades:
        listas = [a for a in actividades if all(escenario.existe_actividad(x) for x in a.dependencias)]
        if not listas:
            errores += [f"actividad {a.id}: dependencias que no existen o forman un ciclo" for a in actividades]
            break
        for a in listas:
            try:
                escenario.agregar_actividad(a)
            except ErrorMotoRX7 as error:
                errores.append(f"actividad {a.id}: {error}")
            actividades.remove(a)
    if errores:
        raise ErrorPersistencia("El escenario tiene errores y no se cargó:\n- " + "\n- ".join(errores))
    return escenario


# ----- Ejecución -----

def ejecucion_a_dict(e: Ejecucion) -> dict:
    return {
        "id": e.id, "algoritmo": e.algoritmo, "fecha": e.fecha.isoformat(), "semilla": e.semilla,
        "parametros": e.parametros, "escenario": escenario_a_dict(e.escenario),
        "plan": {"asignaciones": [{"actividad": s.actividad_id, "recursos": s.recursos,
                                   "inicio": s.inicio.isoformat(), "fin": s.fin.isoformat()}
                                  for s in e.plan.asignaciones],
                 "pendientes": e.plan.pendientes},
        "incidencias": [vars(i) for i in e.informe.incidencias],
        "retrasos": [vars(r) for r in e.informe.retrasos],
        "metricas": vars(e.metricas), "evolucion": e.evolucion,
    }


def ejecucion_de_dict(d: dict) -> Ejecucion:
    plan = Planificacion(
        [Asignacion(s["actividad"], s["recursos"], _fecha(s["inicio"]), _fecha(s["fin"]))
         for s in d["plan"]["asignaciones"]],
        d["plan"]["pendientes"])
    informe = Informe([Incidencia(**i) for i in d["incidencias"]], [Retraso(**r) for r in d["retrasos"]])
    return Ejecucion(d["algoritmo"], _fecha(d["fecha"]), d["semilla"], d["parametros"],
                     escenario_de_dict(d["escenario"]), plan, informe, Metricas(**d["metricas"]),
                     d["evolucion"], d["id"])
