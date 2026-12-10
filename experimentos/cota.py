"""Cota superior de la aptitud, para interpretar las mejoras.  Uso: python -m experimentos.cota

Supone un plan ideal: asigna todo lo que no tiene una causa insalvable, sin retraso y con el
recurso compatible más barato en cada plaza. Ignora calendarios y capacidades, por lo que
puede ser inalcanzable, pero ningún plan factible la supera.
"""

from __future__ import annotations

import json
from statistics import mean

from motorx7.algoritmos import Pesos
from motorx7.algoritmos.agenda import Problema
from motorx7.escenarios import Tamano, generar_escenario

from .figuras import SALIDA


def cota_superior(tamano: Tamano, semilla: int) -> tuple[int, float]:
    """(máximo de actividades asignables, cota de aptitud)"""
    escenario = generar_escenario(tamano, semilla)
    problema = Problema(escenario)
    bloqueadas: set[int] = set()
    for a in problema.orden_ejecutable(range(len(problema))):
        if problema.motivo_fijo[a] or any(p in bloqueadas for p in problema.previas[a]):
            bloqueadas.add(a)
    mas_caro = max(problema.costos)
    prioridad = perdida = tope = costo = 0.0
    for a, identificador in enumerate(problema.ids):
        peso = escenario.actividades[identificador].prioridad.peso
        tarifas = [[problema.costos[r] for r in plaza] or [mas_caro] for plaza in problema.candidatos[a]]
        maximo = sum(map(max, tarifas)) * problema.duracion[a] / 60
        prioridad += peso
        tope += maximo
        if a in bloqueadas:
            perdida += peso
            costo += maximo
        else:
            costo += sum(map(min, tarifas)) * problema.duracion[a] / 60
    w = Pesos()
    return (len(problema) - len(bloqueadas),
            1 - (w.asignacion + w.retraso) * perdida / prioridad - w.costo * costo / tope)


def main() -> None:
    datos = json.loads((SALIDA / "resultados.json").read_text(encoding="utf-8"))
    resultado = {}
    for tamano in Tamano:
        filas = []
        for semilla in datos["configuracion"]["semillas_escenario"]:
            propias = [f for f in datos["algoritmos"] if (f["tamano"], f["semilla_escenario"]) == (tamano.name, semilla)]
            inicial = next(f for f in propias if f["variante"] == "inicial")
            geneticas = [f for f in propias if f["variante"] == "genetico"]
            asignables, cota = cota_superior(tamano, semilla)
            assert all(f["aptitud"] <= cota + 1e-9 and f["asignadas"] <= asignables for f in propias)
            genetico = mean(f["aptitud"] for f in geneticas)
            brecha = cota - inicial["aptitud"]
            filas.append({"semilla": semilla, "asignables": asignables, "cota": cota,
                          "asignadas_inicial": inicial["asignadas"],
                          "asignadas_genetico": [f["asignadas"] for f in geneticas],
                          "brecha_inicial": brecha, "brecha_genetico": cota - genetico,
                          # None: la solución inicial ya alcanza la cota, es óptima.
                          "brecha_cerrada": (genetico - inicial["aptitud"]) / brecha if brecha > 1e-9 else None})
        resultado[tamano.name] = filas
        for f in filas:
            print(tamano.name, f)
    (SALIDA / "cota.json").write_text(json.dumps(resultado, indent=1), encoding="utf-8")


if __name__ == "__main__":
    main()
