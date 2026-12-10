"""Algoritmos de grafos usados por el dominio: ciclos y emparejamiento bipartito."""

from __future__ import annotations

from collections.abc import Collection, Hashable, Mapping, Sequence


def buscar_ciclo(dependencias: Mapping[str, Collection[str]]) -> tuple[str, ...] | None:
    """Devuelve la cadena de un ciclo (A, B, A) o None. DFS iterativo: no agota la pila."""
    terminados: set[str] = set()
    for raiz in sorted(dependencias):
        if raiz in terminados:
            continue
        camino = [raiz]
        en_camino = {raiz}
        pila = [iter(sorted(dependencias[raiz]))]
        while pila:
            siguiente = next(pila[-1], None)
            if siguiente is None:
                pila.pop()
                nodo = camino.pop()
                en_camino.discard(nodo)
                terminados.add(nodo)
            elif siguiente in en_camino:
                return (*camino[camino.index(siguiente):], siguiente)
            elif siguiente in dependencias and siguiente not in terminados:
                camino.append(siguiente)
                en_camino.add(siguiente)
                pila.append(iter(sorted(dependencias[siguiente])))
    return None


def emparejar[T: Hashable](opciones: Sequence[Sequence[T]]) -> list[T] | None:
    """Asigna a cada plaza una opción distinta (algoritmo de Kuhn); None si es imposible.

    Respeta el orden de preferencia y solo mueve una elección previa cuando es
    necesario para que todas las plazas queden cubiertas.
    """
    ocupante: dict[T, int] = {}

    def ubicar(plaza: int, visitados: set[T]) -> bool:
        for opcion in opciones[plaza]:
            if opcion not in ocupante:
                ocupante[opcion] = plaza
                return True
        for opcion in opciones[plaza]:
            if opcion not in visitados:
                visitados.add(opcion)
                if ubicar(ocupante[opcion], visitados):
                    ocupante[opcion] = plaza
                    return True
        return False

    for plaza in range(len(opciones)):
        if not ubicar(plaza, set()):
            return None
    eleccion = {plaza: opcion for opcion, plaza in ocupante.items()}
    return [eleccion[plaza] for plaza in range(len(opciones))]
