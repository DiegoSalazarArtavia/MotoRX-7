"""Algoritmo genético propio (sin bibliotecas de optimización).

Cromosoma = (orden, preferencias)
  orden         permutación de actividades: en qué turno reserva cada una.
  preferencias  un gen por plaza de cada actividad: 0 = «el más barato que esté libre»;
                k > 0 = «esperar al k-ésimo recurso compatible, de menor a mayor costo».
"""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import asdict, dataclass
from random import Random

from motorx7.dominio import ErrorValidacion, Escenario, Planificacion
from motorx7.dominio.ejecucion import Generacion
from motorx7.reglas import MotorReglas

from .agenda import SIN_HORARIO, Agenda, Problema
from .aptitud import FuncionAptitud, Pesos
from .base import Planificador, Progreso
from .inicial import Criterio, ordenar_actividades

PROBABILIDAD_PREFERENCIA = 0.3  # genes distintos de 0 en los individuos aleatorios


@dataclass(frozen=True, slots=True)
class Cromosoma:
    orden: tuple[int, ...]
    preferencias: tuple[tuple[int, ...], ...]


@dataclass(frozen=True, slots=True)
class Individuo:
    cromosoma: Cromosoma
    aptitud: float

    @property
    def factible(self) -> bool:
        return self.aptitud >= 0


@dataclass(frozen=True, slots=True)
class ParametrosGeneticos:
    poblacion: int = 40
    generaciones: int = 60
    prob_cruzamiento: float = 0.85
    prob_mutacion: float = 0.30
    elitismo: int = 2
    torneo: int = 3
    paciencia: int = 20  # generaciones seguidas sin mejora antes de parar; 0 = no parar
    sembrar_inicial: bool = True  # incluir la solución voraz en la población
    semilla: int = 2026

    def __post_init__(self) -> None:
        for campo, minimo, maximo in (("poblacion", 4, 1000), ("generaciones", 1, 5000),
                                      ("elitismo", 0, self.poblacion - 1), ("torneo", 1, self.poblacion),
                                      ("paciencia", 0, 5000)):
            valor = getattr(self, campo)
            if type(valor) is not int or not minimo <= valor <= maximo:
                raise ErrorValidacion(campo, f"debe ser un entero entre {minimo} y {maximo}")
        for campo in ("prob_cruzamiento", "prob_mutacion"):
            if not 0 <= getattr(self, campo) <= 1:
                raise ErrorValidacion(campo, "debe estar entre 0 y 1")
        if type(self.semilla) is not int:
            raise ErrorValidacion("semilla", "debe ser un entero")


class Evaluador:
    """Decodifica, valida con el motor de reglas y puntúa. No guarda estado entre llamadas."""

    def __init__(self, escenario: Escenario, pesos: Pesos = Pesos(), motor: MotorReglas | None = None) -> None:
        self.escenario = escenario
        self.problema = Problema(escenario)
        self._motor = motor or MotorReglas()
        self._aptitud = FuncionAptitud(escenario, pesos)

    def decodificar(self, cromosoma: Cromosoma) -> Planificacion:
        problema = self.problema
        agenda = Agenda(problema)
        for a in problema.orden_ejecutable(cromosoma.orden):
            motivo = agenda.motivo_bloqueo(a)
            if motivo is not None:
                agenda.descartar(a, motivo)
                continue
            candidatos, genes = problema.candidatos[a], cromosoma.preferencias[a]
            hueco = None
            if any(genes):
                hueco = agenda.buscar(a, [(c[g - 1],) if g else c for c, g in zip(candidatos, genes)])
            if hueco is None:  # sin preferencia, o la preferencia no cabe en el horizonte
                hueco = agenda.buscar(a, candidatos)
            if hueco is None:
                agenda.descartar(a, SIN_HORARIO)
            else:
                agenda.reservar(a, *hueco)
        return agenda.a_planificacion()

    def evaluar(self, cromosoma: Cromosoma) -> Individuo:
        plan = self.decodificar(cromosoma)
        return Individuo(cromosoma, self._aptitud(plan, self._motor.validar(self.escenario, plan)))


# --- Operadores: reciben el generador aleatorio, nunca usan el global -------------------

def cromosoma_aleatorio(problema: Problema, rng: Random) -> Cromosoma:
    orden = list(range(len(problema)))
    rng.shuffle(orden)
    preferencias = tuple(tuple(_gen_aleatorio(len(c), rng) for c in plazas) for plazas in problema.candidatos)
    return Cromosoma(tuple(problema.orden_ejecutable(orden)), preferencias)


def _gen_aleatorio(opciones: int, rng: Random) -> int:
    return rng.randint(1, opciones) if opciones and rng.random() < PROBABILIDAD_PREFERENCIA else 0


def seleccionar(poblacion: list[Individuo], torneo: int, rng: Random) -> Individuo:
    """Torneo: gana el más apto entre «torneo» individuos tomados al azar."""
    return max(rng.sample(poblacion, torneo), key=lambda i: i.aptitud)


def cruzar(madre: Cromosoma, padre: Cromosoma, rng: Random) -> Cromosoma:
    """Cruce de orden (OX) para la permutación y cruce uniforme para las preferencias."""
    n = len(madre.orden)
    i, j = sorted((rng.randrange(n), rng.randrange(n)))
    segmento = madre.orden[i:j + 1]
    incluidas = set(segmento)
    resto = [a for a in padre.orden if a not in incluidas]
    orden = (*resto[:i], *segmento, *resto[i:])
    preferencias = tuple(m if rng.random() < 0.5 else p for m, p in zip(madre.preferencias, padre.preferencias))
    return Cromosoma(orden, preferencias)


def mutar(cromosoma: Cromosoma, problema: Problema, rng: Random) -> Cromosoma:
    """Cambia de turno algunas actividades y sortea de nuevo algunas preferencias."""
    n = len(problema)
    orden = list(cromosoma.orden)
    preferencias = list(cromosoma.preferencias)
    for _ in range(rng.randint(1, max(1, n // 20))):
        orden.insert(rng.randrange(n), orden.pop(rng.randrange(n)))
        a = rng.randrange(n)
        preferencias[a] = tuple(_gen_aleatorio(len(c), rng) for c in problema.candidatos[a])
    return Cromosoma(tuple(orden), tuple(preferencias))


def reparar(cromosoma: Cromosoma, problema: Problema) -> Cromosoma:
    """Tras cruzar o mutar, adelanta las dependencias que hayan quedado detrás."""
    return Cromosoma(tuple(problema.orden_ejecutable(cromosoma.orden)), cromosoma.preferencias)


def describir(cromosoma: Cromosoma, problema: Problema) -> list[dict[str, object]]:
    """Lectura humana del cromosoma: turno, actividad y preferencia de cada plaza."""
    return [{"turno": turno, "actividad": problema.ids[a],
             "preferencias": [problema.recursos[c[g - 1]] if g else "el más barato libre"
                              for c, g in zip(problema.candidatos[a], cromosoma.preferencias[a])]}
            for turno, a in enumerate(cromosoma.orden, 1)]


class PlanificadorGenetico(Planificador):
    nombre = "Algoritmo genético"

    def __init__(self, parametros: ParametrosGeneticos = ParametrosGeneticos(), pesos: Pesos = Pesos(),
                 motor: MotorReglas | None = None) -> None:
        super().__init__(pesos, motor)
        self._p = parametros

    @property
    def semilla(self) -> int:
        return self._p.semilla

    def parametros(self) -> Mapping[str, object]:
        return asdict(self._p)

    def _planificar(self, escenario: Escenario,
                    progreso: Progreso | None) -> tuple[Planificacion, tuple[Generacion, ...]]:
        p, rng = self._p, Random(self._p.semilla)
        evaluador = Evaluador(escenario, self.pesos, self.motor)
        problema = evaluador.problema

        poblacion = [evaluador.evaluar(c) for c in self._poblacion_inicial(escenario, problema, rng)]
        mejor = max(poblacion, key=lambda i: i.aptitud)
        evolucion = [_resumir(0, poblacion, mejor)]
        sin_mejora = 0
        for numero in range(1, p.generaciones + 1):
            # Los inviables tienen aptitud negativa: quedan al final y no pasan como élite.
            elite = [i for i in sorted(poblacion, key=lambda i: -i.aptitud)[:p.elitismo] if i.factible]
            hijos: list[Individuo] = []
            while len(elite) + len(hijos) < p.poblacion:
                madre, padre = seleccionar(poblacion, p.torneo, rng), seleccionar(poblacion, p.torneo, rng)
                hijo = madre.cromosoma
                if rng.random() < p.prob_cruzamiento:
                    hijo = cruzar(hijo, padre.cromosoma, rng)
                if rng.random() < p.prob_mutacion:
                    hijo = mutar(hijo, problema, rng)
                hijo = reparar(hijo, problema)
                hijos.append(madre if hijo == madre.cromosoma else evaluador.evaluar(hijo))
            poblacion = elite + hijos
            candidato = max(poblacion, key=lambda i: i.aptitud)
            if candidato.aptitud > mejor.aptitud:
                mejor, sin_mejora = candidato, 0
            else:
                sin_mejora += 1
            evolucion.append(_resumir(numero, poblacion, mejor))
            if progreso:
                progreso(numero, p.generaciones, mejor.aptitud)
            if p.paciencia and sin_mejora >= p.paciencia:
                break
        return evaluador.decodificar(mejor.cromosoma), tuple(evolucion)

    def _poblacion_inicial(self, escenario: Escenario, problema: Problema, rng: Random) -> list[Cromosoma]:
        """Solución voraz + variantes de ella (mitad) + individuos aleatorios (mitad)."""
        if not self._p.sembrar_inicial:
            return [cromosoma_aleatorio(problema, rng) for _ in range(self._p.poblacion)]
        voraz = Cromosoma(tuple(ordenar_actividades(escenario, problema, Criterio.PRIORIDAD)),
                          tuple(tuple(0 for _ in plazas) for plazas in problema.candidatos))
        variantes = [reparar(mutar(voraz, problema, rng), problema) for _ in range(self._p.poblacion // 2 - 1)]
        aleatorios = [cromosoma_aleatorio(problema, rng)
                      for _ in range(self._p.poblacion - 1 - len(variantes))]
        return [voraz, *variantes, *aleatorios]


def _resumir(numero: int, poblacion: list[Individuo], mejor: Individuo) -> Generacion:
    aptitudes = [i.aptitud for i in poblacion]
    return Generacion(numero, mejor.aptitud, sum(aptitudes) / len(aptitudes), min(aptitudes),
                      sum(i.factible for i in poblacion))
