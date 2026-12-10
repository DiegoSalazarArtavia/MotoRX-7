"""Conversión entre objetos del dominio y JSON, con validación del esquema al leer."""

from __future__ import annotations

import csv
import hashlib
import io
import json
from collections.abc import Callable, Mapping
from dataclasses import asdict
from datetime import datetime
from typing import Any

from motorx7.dominio import (
    Actividad,
    Asignacion,
    ErrorEscenario,
    ErrorPersistencia,
    ErrorValidacion,
    Escenario,
    Incidencia,
    Informe,
    Intervalo,
    Planificacion,
    Recurso,
    Requisito,
    Retraso,
    crear_recurso,
)
from motorx7.dominio.ejecucion import Ejecucion, Generacion, Metricas

VERSION = 1
Json = dict[str, Any]


def a_texto(datos: object) -> str:
    """JSON canónico: mismo contenido, mismo texto (sirve para calcular huellas)."""
    return json.dumps(datos, ensure_ascii=False, sort_keys=True, separators=(",", ":"), allow_nan=False)


def _huella(datos: object) -> str:
    return hashlib.sha256(a_texto(datos).encode("utf-8")).hexdigest()


# --- Escritura -----------------------------------------------------------------------------

def _intervalo(i: Intervalo) -> list[str]:
    return [i.inicio.isoformat(timespec="minutes"), i.fin.isoformat(timespec="minutes")]


def recurso_a_json(r: Recurso) -> Json:
    return {"id": r.id, "nombre": r.nombre, "tipo": str(r.tipo), "capacidad": r.capacidad,
            "costo_hora": r.costo_hora, "habilidades": sorted(r.habilidades),
            "disponibilidad": [_intervalo(i) for i in r.disponibilidad], "activo": r.activo}


def actividad_a_json(a: Actividad) -> Json:
    return {"id": a.id, "descripcion": a.descripcion, "duracion": a.duracion, "prioridad": str(a.prioridad),
            "inicio_permitido": a.inicio_permitido.isoformat(timespec="minutes"),
            "fecha_limite": a.fecha_limite.isoformat(timespec="minutes"),
            "requisitos": [{"tipo": str(q.tipo), "habilidades": sorted(q.habilidades), "cantidad": q.cantidad}
                           for q in a.requisitos],
            "dependencias": sorted(a.dependencias), "estado": str(a.estado)}


def escenario_a_json(e: Escenario) -> Json:
    return {"version": VERSION, "nombre": e.nombre, "semilla": e.semilla, "configuracion": e.configuracion,
            "horizonte": _intervalo(e.horizonte),
            "recursos": [recurso_a_json(e.recursos[i]) for i in sorted(e.recursos)],
            "actividades": [actividad_a_json(e.actividades[i]) for i in sorted(e.actividades)]}


def plan_a_json(p: Planificacion) -> Json:
    return {"asignaciones": [{"actividad": s.actividad_id, "recursos": list(s.recursos),
                              "intervalo": _intervalo(s.intervalo)} for s in p.asignaciones],
            "pendientes": dict(p.pendientes)}


def ejecucion_a_json(e: Ejecucion) -> Json:
    return {"version": VERSION, "id": e.id, "algoritmo": e.algoritmo, "parametros": dict(e.parametros),
            "semilla": e.semilla, "fecha": e.fecha.isoformat(), "escenario": escenario_a_json(e.escenario),
            "plan": plan_a_json(e.plan),
            "informe": {"incidencias": [asdict(i) for i in e.informe.incidencias],
                        "retrasos": [asdict(r) for r in e.informe.retrasos]},
            "metricas": asdict(e.metricas), "evolucion": [asdict(g) for g in e.evolucion],
            "notas": dict(e.notas)}


def huella_escenario(e: Escenario) -> str:
    """Identifica los datos de entrada; el nombre y la semilla no influyen en el resultado."""
    datos = escenario_a_json(e)
    return _huella({k: datos[k] for k in ("horizonte", "recursos", "actividades")})


def huella_plan(p: Planificacion) -> str:
    return _huella(plan_a_json(p))


def asignaciones_a_csv(e: Ejecucion) -> str:
    salida = io.StringIO()
    escritor = csv.writer(salida, lineterminator="\n")
    escritor.writerow(["actividad", "descripcion", "recursos", "inicio", "fin", "estado", "motivo"])
    for s in e.plan.asignaciones:
        escritor.writerow([s.actividad_id, e.escenario.actividades[s.actividad_id].descripcion,
                           " ".join(s.recursos), *_intervalo(s.intervalo), "asignada", ""])
    for a, motivo in e.plan.pendientes.items():
        escritor.writerow([a, e.escenario.actividades[a].descripcion, "", "", "", "pendiente", motivo])
    return salida.getvalue()


# --- Lectura -------------------------------------------------------------------------------

def _instante(valor: object, campo: str) -> datetime:
    if not isinstance(valor, str):
        raise ErrorValidacion(campo, "debe ser una fecha ISO (2027-01-11T08:00)")
    try:
        return datetime.fromisoformat(valor)
    except ValueError:
        raise ErrorValidacion(campo, f"fecha inválida ({valor})") from None


def _leer_intervalo(valor: object, campo: str) -> Intervalo:
    if not isinstance(valor, (list, tuple)) or len(valor) != 2:
        raise ErrorValidacion(campo, "debe ser un par [inicio, fin]")
    return Intervalo(_instante(valor[0], campo), _instante(valor[1], campo))


def _lista(datos: Mapping[str, Any], campo: str) -> list[Any]:
    valor = datos[campo]
    if not isinstance(valor, list):
        raise ErrorValidacion(campo, "debe ser una lista")
    return valor


def recurso_de_json(d: Json) -> Recurso:
    return crear_recurso(d["tipo"], id=d["id"], nombre=d["nombre"], capacidad=d["capacidad"],
                         costo_hora=d["costo_hora"], habilidades=_lista(d, "habilidades"),
                         disponibilidad=[_leer_intervalo(i, "disponibilidad") for i in _lista(d, "disponibilidad")],
                         activo=d.get("activo", True))


def actividad_de_json(d: Json) -> Actividad:
    return Actividad(d["id"], d["descripcion"], d["duracion"], d["prioridad"],
                     _instante(d["inicio_permitido"], "inicio_permitido"),
                     _instante(d["fecha_limite"], "fecha_limite"),
                     tuple(Requisito(q["tipo"], _lista(q, "habilidades"), q.get("cantidad", 1))
                           for q in _lista(d, "requisitos")),
                     frozenset(_lista({"dependencias": [], **d}, "dependencias")), d.get("estado", "pendiente"))


def _leer_todos(datos: Json, campo: str, leer: Callable[[Json], Any], errores: list[str]) -> list[Any]:
    """Intenta leer cada elemento y acumula los errores con su posición."""
    resultado = []
    for n, elemento in enumerate(_lista(datos, campo), 1):
        etiqueta = elemento.get("id", f"n.º {n}") if isinstance(elemento, dict) else f"n.º {n}"
        try:
            resultado.append(leer(elemento))
        except KeyError as error:
            errores.append(f"{campo} {etiqueta}: falta el campo {error}")
        except ErrorValidacion as error:
            errores.append(f"{campo} {etiqueta}: {error}")
        except (TypeError, AttributeError):
            errores.append(f"{campo} {etiqueta}: estructura incorrecta")
    return resultado


def escenario_de_json(datos: object) -> Escenario:
    if not isinstance(datos, dict):
        raise ErrorEscenario(["el archivo no contiene un escenario"])
    if datos.get("version") != VERSION:
        raise ErrorEscenario([f"versión de formato no compatible ({datos.get('version')})"])
    errores: list[str] = []
    try:
        horizonte = _leer_intervalo(datos["horizonte"], "horizonte")
        recursos = _leer_todos(datos, "recursos", recurso_de_json, errores)
        actividades = _leer_todos(datos, "actividades", actividad_de_json, errores)
        nombre, semilla, configuracion = datos["nombre"], datos.get("semilla"), datos.get("configuracion") or {}
        if semilla is not None and type(semilla) is not int:
            raise ErrorValidacion("semilla", "debe ser un entero")
        if not isinstance(configuracion, dict):
            raise ErrorValidacion("configuracion", "debe ser un objeto")
        if errores:
            raise ErrorEscenario(errores)
        return Escenario.construir(nombre, horizonte, recursos, actividades, semilla, configuracion)
    except KeyError as error:
        raise ErrorEscenario([*errores, f"falta el campo {error}"]) from None
    except ErrorValidacion as error:
        raise ErrorEscenario([*errores, str(error)]) from None


def plan_de_json(d: Json) -> Planificacion:
    return Planificacion(tuple(Asignacion(s["actividad"], tuple(s["recursos"]),
                                          _leer_intervalo(s["intervalo"], "intervalo"))
                               for s in d["asignaciones"]), d["pendientes"])


def ejecucion_de_json(d: Json) -> Ejecucion:
    """Reconstruye la ejecución tal como se guardó, sin recalcular nada."""
    try:
        return Ejecucion(
            id=d["id"], algoritmo=d["algoritmo"], parametros=d["parametros"], semilla=d["semilla"],
            fecha=datetime.fromisoformat(d["fecha"]), escenario=escenario_de_json(d["escenario"]),
            plan=plan_de_json(d["plan"]),
            informe=Informe(tuple(Incidencia(**i) for i in d["informe"]["incidencias"]),
                            tuple(Retraso(**r) for r in d["informe"]["retrasos"])),
            metricas=Metricas(**d["metricas"]), evolucion=tuple(Generacion(**g) for g in d["evolucion"]),
            notas=d["notas"])
    except (KeyError, TypeError, ValueError, AttributeError, ErrorValidacion, ErrorEscenario) as error:
        raise ErrorPersistencia(f"La ejecución guardada tiene un formato inválido: {error}") from error


def leer_texto_escenario(texto: str | bytes) -> Escenario:
    try:
        datos = json.loads(texto)
    except (ValueError, RecursionError) as error:  # JSONDecodeError y UnicodeDecodeError son ValueError
        raise ErrorPersistencia(f"El archivo no es JSON válido: {error}") from error
    return escenario_de_json(datos)


def escribir_texto_escenario(e: Escenario) -> str:
    return json.dumps(escenario_a_json(e), ensure_ascii=False, indent=1)
