"""Guarda escenarios y ejecuciones en SQLite, y escenarios en archivos JSON."""

from __future__ import annotations

import csv
import io
import json
import sqlite3
from contextlib import closing
from dataclasses import replace
from datetime import datetime
from pathlib import Path

from motorx7.dominio import Ejecucion, ErrorPersistencia, Escenario

from .convertir import ejecucion_a_dict, ejecucion_de_dict, escenario_a_dict, escenario_de_dict

TABLAS = """
CREATE TABLE IF NOT EXISTS escenarios (
    numero INTEGER PRIMARY KEY AUTOINCREMENT,
    nombre TEXT NOT NULL, fecha TEXT NOT NULL, semilla INTEGER, datos TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS ejecuciones (
    numero INTEGER PRIMARY KEY AUTOINCREMENT,
    fecha TEXT NOT NULL, algoritmo TEXT NOT NULL, semilla INTEGER, estado TEXT NOT NULL,
    escenario TEXT NOT NULL, datos TEXT NOT NULL
);
"""


class Repositorio:
    def __init__(self, ruta: str | Path) -> None:
        self.ruta = Path(ruta)
        self.ruta.parent.mkdir(parents=True, exist_ok=True)
        self._ejecutar(lambda bd: bd.executescript(TABLAS))

    def _ejecutar(self, operacion):
        """Abre la base, hace la operación como una transacción (todo o nada) y la cierra."""
        try:
            with closing(sqlite3.connect(self.ruta)) as bd:
                with bd:  # si algo falla, se deshace todo
                    return operacion(bd)
        except sqlite3.Error as error:
            raise ErrorPersistencia(f"Error en la base de datos: {error}") from error

    # ----- Escenarios -----
    def guardar_escenario(self, e: Escenario) -> str:
        texto = json.dumps(escenario_a_dict(e), ensure_ascii=False)
        numero = self._ejecutar(lambda bd: bd.execute(
            "INSERT INTO escenarios (nombre, fecha, semilla, datos) VALUES (?, ?, ?, ?)",
            (e.nombre, datetime.now().isoformat(timespec="seconds"), e.semilla, texto)).lastrowid)
        return f"S{numero:03d}"

    def listar_escenarios(self) -> list[tuple]:
        return self._ejecutar(lambda bd: [
            (f"S{n:03d}", nombre, fecha, semilla) for n, nombre, fecha, semilla in
            bd.execute("SELECT numero, nombre, fecha, semilla FROM escenarios ORDER BY numero DESC")])

    def abrir_escenario(self, id: str) -> Escenario:
        fila = self._ejecutar(lambda bd: bd.execute(
            "SELECT datos FROM escenarios WHERE numero = ?", (_numero(id),)).fetchone())
        if fila is None:
            raise ErrorPersistencia(f"No existe el escenario {id}")
        return escenario_de_dict(_leer_json(fila[0], id))

    def eliminar_escenario(self, id: str) -> None:
        self._eliminar("escenarios", id)

    # ----- Ejecuciones -----
    def guardar_ejecucion(self, e: Ejecucion) -> Ejecucion:
        """Guarda la ejecución y devuelve una copia con su ID (E001, E002...)."""
        def guardar(bd):
            numero = bd.execute(
                "INSERT INTO ejecuciones (fecha, algoritmo, semilla, estado, escenario, datos) "
                "VALUES (?, ?, ?, ?, ?, '')",
                (e.fecha.isoformat(), e.algoritmo, e.semilla, e.informe.estado, e.escenario.nombre)).lastrowid
            guardada = replace(e, id=f"E{numero:03d}")
            bd.execute("UPDATE ejecuciones SET datos = ? WHERE numero = ?",
                       (json.dumps(ejecucion_a_dict(guardada), ensure_ascii=False), numero))
            return guardada
        return self._ejecutar(guardar)

    def listar_ejecuciones(self) -> list[tuple]:
        return self._ejecutar(lambda bd: [
            (f"E{n:03d}", *resto) for n, *resto in
            bd.execute("SELECT numero, fecha, algoritmo, semilla, estado, escenario FROM ejecuciones "
                       "ORDER BY numero DESC")])

    def abrir_ejecucion(self, id: str) -> Ejecucion:
        """Devuelve la ejecución tal como se guardó, sin volver a calcularla."""
        fila = self._ejecutar(lambda bd: bd.execute(
            "SELECT datos FROM ejecuciones WHERE numero = ?", (_numero(id),)).fetchone())
        if fila is None:
            raise ErrorPersistencia(f"No existe la ejecución {id}")
        try:
            return ejecucion_de_dict(_leer_json(fila[0], id))
        except (KeyError, TypeError, ValueError) as error:
            raise ErrorPersistencia(f"La ejecución {id} está dañada: {error}") from error

    def eliminar_ejecucion(self, id: str) -> None:
        self._eliminar("ejecuciones", id)

    def _eliminar(self, tabla: str, id: str) -> None:
        borradas = self._ejecutar(lambda bd: bd.execute(
            f"DELETE FROM {tabla} WHERE numero = ?", (_numero(id),)).rowcount)
        if not borradas:
            raise ErrorPersistencia(f"No existe {id}")


def _numero(id: str) -> int:
    """'E007' -> 7"""
    if len(id) < 2 or not id[1:].isdigit():
        raise ErrorPersistencia(f"ID inválido: {id}")
    return int(id[1:])


def _leer_json(texto: str, nombre: str) -> dict:
    try:
        return json.loads(texto)
    except json.JSONDecodeError as error:
        raise ErrorPersistencia(f"{nombre} está dañado y no se puede leer") from error


# ----- Archivos -----

def exportar_escenario(e: Escenario) -> str:
    return json.dumps(escenario_a_dict(e), ensure_ascii=False, indent=2)


def importar_escenario(texto: str | bytes) -> Escenario:
    return escenario_de_dict(_leer_json(texto, "El archivo"))


def exportar_ejecucion(e: Ejecucion) -> str:
    return json.dumps(ejecucion_a_dict(e), ensure_ascii=False, indent=2)


def asignaciones_csv(e: Ejecucion) -> str:
    salida = io.StringIO()
    escritor = csv.writer(salida)
    escritor.writerow(["actividad", "recursos", "inicio", "fin"])
    for s in e.plan.asignaciones:
        escritor.writerow([s.actividad_id, " ".join(s.recursos), s.inicio.isoformat(), s.fin.isoformat()])
    return salida.getvalue()
