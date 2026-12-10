"""Repositorio SQLite de escenarios y ejecuciones."""

from __future__ import annotations

import hashlib
import json
import sqlite3
from collections.abc import Iterator
from contextlib import contextmanager
from dataclasses import dataclass, replace
from datetime import datetime
from pathlib import Path

from motorx7.dominio import ErrorPersistencia, Escenario
from motorx7.dominio.ejecucion import Ejecucion

from .serializacion import (
    VERSION,
    a_texto,
    actividad_a_json,
    ejecucion_a_json,
    ejecucion_de_json,
    escenario_a_json,
    escenario_de_json,
    huella_escenario,
    recurso_a_json,
)

ESQUEMA = """
CREATE TABLE IF NOT EXISTS escenarios (
    numero INTEGER PRIMARY KEY AUTOINCREMENT,
    nombre TEXT NOT NULL, fecha TEXT NOT NULL, semilla INTEGER, huella TEXT NOT NULL,
    cabecera TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS recursos (
    escenario INTEGER NOT NULL REFERENCES escenarios(numero) ON DELETE CASCADE,
    id TEXT NOT NULL, tipo TEXT NOT NULL, activo INTEGER NOT NULL, datos TEXT NOT NULL,
    PRIMARY KEY (escenario, id)
);
CREATE TABLE IF NOT EXISTS actividades (
    escenario INTEGER NOT NULL REFERENCES escenarios(numero) ON DELETE CASCADE,
    id TEXT NOT NULL, prioridad TEXT NOT NULL, estado TEXT NOT NULL, datos TEXT NOT NULL,
    PRIMARY KEY (escenario, id)
);
CREATE TABLE IF NOT EXISTS ejecuciones (
    numero INTEGER PRIMARY KEY AUTOINCREMENT,
    fecha TEXT NOT NULL, algoritmo TEXT NOT NULL, semilla INTEGER, estado TEXT NOT NULL,
    escenario TEXT NOT NULL, huella_escenario TEXT NOT NULL,
    datos TEXT NOT NULL, suma TEXT NOT NULL
);
"""


@dataclass(frozen=True, slots=True)
class FichaEscenario:
    id: str
    nombre: str
    fecha: str
    semilla: int | None


@dataclass(frozen=True, slots=True)
class FichaEjecucion:
    id: str
    fecha: str
    algoritmo: str
    semilla: int | None
    estado: str
    escenario: str
    huella_escenario: str


def _suma(texto: str) -> str:
    return hashlib.sha256(texto.encode("utf-8")).hexdigest()


def _numero(identificador: str, prefijo: str) -> int:
    if not identificador.startswith(prefijo) or not identificador[len(prefijo):].isdigit():
        raise ErrorPersistencia(f"Identificador inválido: {identificador}")
    return int(identificador[len(prefijo):])


class Repositorio:
    """Cada operación abre su conexión y es una transacción: se guarda todo o nada."""

    def __init__(self, ruta: str | Path) -> None:
        self._ruta = Path(ruta)
        try:
            self._ruta.parent.mkdir(parents=True, exist_ok=True)
        except OSError as error:
            raise ErrorPersistencia(f"No se puede usar {self._ruta}: {error}") from error
        with self._conexion() as bd:
            bd.executescript(ESQUEMA)

    @contextmanager
    def _conexion(self) -> Iterator[sqlite3.Connection]:
        try:
            bd = sqlite3.connect(self._ruta)
            try:
                bd.execute("PRAGMA foreign_keys = ON")
                with bd:  # confirma al salir; revierte si hubo una excepción
                    yield bd
            finally:
                bd.close()
        except sqlite3.Error as error:
            raise ErrorPersistencia(f"Base de datos inaccesible o corrupta ({self._ruta.name}): {error}") from error

    # --- Escenarios ---------------------------------------------------------
    def guardar_escenario(self, e: Escenario) -> str:
        datos = escenario_a_json(e)
        cabecera = {k: v for k, v in datos.items() if k not in ("recursos", "actividades")}
        with self._conexion() as bd:
            numero = bd.execute(
                "INSERT INTO escenarios (nombre, fecha, semilla, huella, cabecera) VALUES (?, ?, ?, ?, ?)",
                (e.nombre, datetime.now().isoformat(timespec="seconds"), e.semilla, huella_escenario(e),
                 a_texto(cabecera))).lastrowid
            bd.executemany("INSERT INTO recursos VALUES (?, ?, ?, ?, ?)",
                           [(numero, r.id, str(r.tipo), int(r.activo), a_texto(recurso_a_json(r)))
                            for r in e.recursos.values()])
            bd.executemany("INSERT INTO actividades VALUES (?, ?, ?, ?, ?)",
                           [(numero, a.id, str(a.prioridad), str(a.estado), a_texto(actividad_a_json(a)))
                            for a in e.actividades.values()])
        return f"S{numero:03d}"

    def abrir_escenario(self, identificador: str) -> Escenario:
        numero = _numero(identificador, "S")
        with self._conexion() as bd:
            fila = bd.execute("SELECT cabecera, huella FROM escenarios WHERE numero = ?", (numero,)).fetchone()
            if fila is None:
                raise ErrorPersistencia(f"No existe el escenario {identificador}")
            recursos = bd.execute("SELECT datos FROM recursos WHERE escenario = ? ORDER BY id", (numero,)).fetchall()
            actividades = bd.execute("SELECT datos FROM actividades WHERE escenario = ? ORDER BY id",
                                     (numero,)).fetchall()
        try:
            datos = {**json.loads(fila[0]), "recursos": [json.loads(r[0]) for r in recursos],
                     "actividades": [json.loads(a[0]) for a in actividades]}
        except (ValueError, TypeError) as error:
            raise ErrorPersistencia(f"El escenario {identificador} está corrupto: {error}") from error
        escenario = escenario_de_json(datos)
        if huella_escenario(escenario) != fila[1]:
            raise ErrorPersistencia(f"El escenario {identificador} está corrupto: su contenido fue alterado")
        return escenario

    def listar_escenarios(self) -> list[FichaEscenario]:
        with self._conexion() as bd:
            filas = bd.execute("SELECT numero, nombre, fecha, semilla FROM escenarios ORDER BY numero DESC").fetchall()
        return [FichaEscenario(f"S{n:03d}", *resto) for n, *resto in filas]

    def eliminar_escenario(self, identificador: str) -> None:
        self._eliminar("escenarios", identificador, "S")

    # --- Ejecuciones --------------------------------------------------------
    def guardar_ejecucion(self, e: Ejecucion) -> Ejecucion:
        """Devuelve una copia con el ID asignado; la original no cambia."""
        with self._conexion() as bd:
            numero = bd.execute(
                "INSERT INTO ejecuciones (fecha, algoritmo, semilla, estado, escenario, huella_escenario, datos, suma)"
                " VALUES (?, ?, ?, ?, ?, ?, '', '')",
                (e.fecha.isoformat(), e.algoritmo, e.semilla, e.informe.estado, e.escenario.nombre,
                 huella_escenario(e.escenario))).lastrowid
            guardada = replace(e, id=f"E{numero:03d}")
            texto = a_texto(ejecucion_a_json(guardada))
            bd.execute("UPDATE ejecuciones SET datos = ?, suma = ? WHERE numero = ?", (texto, _suma(texto), numero))
        return guardada

    def texto_ejecucion(self, identificador: str) -> str:
        with self._conexion() as bd:
            fila = bd.execute("SELECT datos, suma FROM ejecuciones WHERE numero = ?",
                              (_numero(identificador, "E"),)).fetchone()
        if fila is None:
            raise ErrorPersistencia(f"No existe la ejecución {identificador}")
        if _suma(fila[0]) != fila[1]:
            raise ErrorPersistencia(f"La ejecución {identificador} está corrupta: su contenido fue alterado")
        return fila[0]

    def abrir_ejecucion(self, identificador: str) -> Ejecucion:
        datos = json.loads(self.texto_ejecucion(identificador))  # la suma garantiza que es nuestro JSON
        if datos.get("version") != VERSION:
            raise ErrorPersistencia(f"Versión de formato no compatible ({datos.get('version')})")
        return ejecucion_de_json(datos)

    def listar_ejecuciones(self) -> list[FichaEjecucion]:
        with self._conexion() as bd:
            filas = bd.execute("SELECT numero, fecha, algoritmo, semilla, estado, escenario, huella_escenario "
                               "FROM ejecuciones ORDER BY numero DESC").fetchall()
        return [FichaEjecucion(f"E{n:03d}", *resto) for n, *resto in filas]

    def eliminar_ejecucion(self, identificador: str) -> None:
        self._eliminar("ejecuciones", identificador, "E")

    def _eliminar(self, tabla: str, identificador: str, prefijo: str) -> None:
        with self._conexion() as bd:  # «tabla» es siempre una constante de esta clase
            borradas = bd.execute(f"DELETE FROM {tabla} WHERE numero = ?",
                                  (_numero(identificador, prefijo),)).rowcount
        if not borradas:
            raise ErrorPersistencia(f"No existe {identificador}")
