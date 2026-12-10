"""Experimentos del artículo.  Uso: python -m experimentos.ejecutar

Guarda en experimentos/resultados/ los datos crudos (JSON y CSV), la configuración y las
características del equipo. Conviene cerrar otros programas: se miden tiempos.
"""

from __future__ import annotations

import csv
import json
import os
import platform
import sys
import timeit
from dataclasses import asdict, replace
from datetime import datetime
from pathlib import Path
from random import Random
from statistics import median
from time import perf_counter

from motorx7.algoritmos import Evaluador, ParametrosGeneticos, Pesos, PlanificadorGenetico, PlanificadorInicial
from motorx7.algoritmos.genetico import cromosoma_aleatorio
from motorx7.dominio.ejecucion import Ejecucion
from motorx7.escenarios import Tamano, caso_demostracion, generar_escenario
from motorx7.funcional import imperativas, transformaciones
from motorx7.paralelismo import EvaluarCromosoma, ReplicaGenetica, ejecutar_paralelo, ejecutar_secuencial
from motorx7.persistencia import Repositorio, escribir_texto_escenario, huella_escenario, huella_plan

RAIZ = Path(__file__).resolve().parents[1]
SALIDA = RAIZ / "experimentos" / "resultados"

SEMILLAS_ESCENARIO = (2026, 2027, 2028, 2029, 2030)
SEMILLAS_GENETICO = (1, 2, 3)
PARAMETROS = ParametrosGeneticos()
REPETICIONES = 5
PROCESOS = (2, 4, 8)
CARGAS = (
    ("Cromosomas, pequeño", Tamano.PEQUENO, EvaluarCromosoma(), 100),
    ("Cromosomas, mediano", Tamano.MEDIANO, EvaluarCromosoma(), 100),
    ("Cromosomas, mediano", Tamano.MEDIANO, EvaluarCromosoma(), 1000),
    ("Cromosomas, grande", Tamano.GRANDE, EvaluarCromosoma(), 200),
    ("Réplicas AG, mediano", Tamano.MEDIANO, ReplicaGenetica(), 32),
)


def fila(tamano: str, variante: str, semilla_escenario: int | None, e: Ejecucion) -> dict[str, object]:
    m = asdict(e.metricas)
    m["violaciones"] = sum(m["violaciones"].values())
    return {"tamano": tamano, "variante": variante, "semilla_escenario": semilla_escenario,
            "semilla_algoritmo": e.semilla, **m, "generaciones": e.evolucion[-1].numero if e.evolucion else None,
            "huella_escenario": huella_escenario(e.escenario)[:12], "huella_plan": huella_plan(e.plan)[:12]}


def busqueda_aleatoria(escenario, semilla: int, evaluaciones: int) -> dict[str, object]:
    """Control: mismo decodificador y presupuesto que el genético, pero sin evolución."""
    evaluador, rng = Evaluador(escenario), Random(semilla)
    inicio = perf_counter()
    mejor = max((evaluador.evaluar(cromosoma_aleatorio(evaluador.problema, rng)) for _ in range(evaluaciones)),
                key=lambda i: i.aptitud)
    return {"aptitud": mejor.aptitud, "tiempo_s": perf_counter() - inicio, "evaluaciones": evaluaciones}


def experimento_algoritmos(repo: Repositorio) -> tuple[list[dict], list[dict], dict[str, list]]:
    filas, control, curvas = [], [], {}
    demo = caso_demostracion()
    for planificador, variante in ((PlanificadorInicial(), "inicial"), (PlanificadorGenetico(PARAMETROS), "genetico")):
        filas.append(fila("DEMO", variante, None, repo.guardar_ejecucion(planificador.ejecutar(demo))))
    for tamano in Tamano:
        for semilla in SEMILLAS_ESCENARIO:
            escenario = generar_escenario(tamano, semilla)
            inicial = PlanificadorInicial().ejecutar(escenario)
            if semilla == SEMILLAS_ESCENARIO[0]:
                repo.guardar_escenario(escenario)
                repo.guardar_ejecucion(inicial)
            filas.append(fila(tamano.name, "inicial", semilla, inicial))
            for semilla_ag in SEMILLAS_GENETICO:
                parametros = replace(PARAMETROS, semilla=semilla_ag)
                genetico = PlanificadorGenetico(parametros).ejecutar(escenario)
                filas.append(fila(tamano.name, "genetico", semilla, genetico))
                if semilla_ag == SEMILLAS_GENETICO[0]:
                    curvas[f"{tamano.name}-{semilla}"] = [asdict(g) for g in genetico.evolucion]
                    if semilla == SEMILLAS_ESCENARIO[0]:
                        repo.guardar_ejecucion(genetico)
                if tamano is Tamano.MEDIANO:  # ablación y control
                    sin_siembra = PlanificadorGenetico(replace(parametros, sembrar_inicial=False)).ejecutar(escenario)
                    filas.append(fila(tamano.name, "genetico_sin_siembra", semilla, sin_siembra))
                    presupuesto = PARAMETROS.poblacion * (PARAMETROS.generaciones + 1)
                    control.append({"semilla_escenario": semilla, "semilla_algoritmo": semilla_ag,
                                    **busqueda_aleatoria(escenario, semilla_ag, presupuesto)})
                print(f"{tamano.name} {semilla}/{semilla_ag}: inicial {inicial.metricas.aptitud:.4f} "
                      f"genético {genetico.metricas.aptitud:.4f} ({genetico.metricas.tiempo_s:.1f} s)", flush=True)
    return filas, control, curvas


def experimento_paralelo() -> list[dict]:
    filas = []
    for nombre, tamano, tarea, evaluaciones in CARGAS:
        escenario = generar_escenario(tamano, SEMILLAS_ESCENARIO[0])
        for repeticion in range(REPETICIONES):
            secuencial = ejecutar_secuencial(escenario, evaluaciones, 1, tarea)
            filas.append({"carga": nombre, "evaluaciones": evaluaciones, "procesos": 1, "repeticion": repeticion,
                          "tiempo_s": secuencial.tiempo_s, "equivalentes": True, "fallos": secuencial.fallos})
            for procesos in PROCESOS:
                paralela = ejecutar_paralelo(escenario, evaluaciones, 1, tarea, procesos)
                filas.append({"carga": nombre, "evaluaciones": evaluaciones, "procesos": procesos,
                              "repeticion": repeticion, "tiempo_s": paralela.tiempo_s,
                              "equivalentes": paralela.resultados == secuencial.resultados,
                              "fallos": paralela.fallos})
        print(f"Paralelismo: {nombre} × {evaluaciones} listo", flush=True)
    return filas


def experimento_funcional() -> list[dict]:
    escenario = generar_escenario(Tamano.GRANDE, SEMILLAS_ESCENARIO[0])
    asignaciones = PlanificadorInicial().ejecutar(escenario).plan.asignaciones
    entradas = {"filtrar_activos": tuple(escenario.recursos.values()),
                "sumar_costos": tuple(map(transformaciones.costo_asignacion(escenario.recursos), asignaciones)),
                "agrupar_por_prioridad": tuple(escenario.actividades.values())}
    filas = []
    for nombre, datos in entradas.items():
        funcional, imperativa = getattr(transformaciones, nombre), getattr(imperativas, nombre)
        tiempos = [median(timeit.repeat(lambda f=f: f(datos), number=1000, repeat=7)) * 1000  # µs por llamada
                   for f in (funcional, imperativa)]
        filas.append({"operacion": nombre, "elementos": len(datos), "funcional_us": tiempos[0],
                      "imperativa_us": tiempos[1], "equivalentes": funcional(datos) == imperativa(datos)})
    return filas


def guardar_csv(nombre: str, filas: list[dict]) -> None:
    with open(SALIDA / f"{nombre}.csv", "w", newline="", encoding="utf-8-sig") as archivo:
        escritor = csv.DictWriter(archivo, filas[0].keys())
        escritor.writeheader()
        escritor.writerows(filas)


def main() -> None:
    SALIDA.mkdir(parents=True, exist_ok=True)
    carpeta = RAIZ / "datos" / "escenarios"
    carpeta.mkdir(parents=True, exist_ok=True)
    (carpeta / "demostracion.json").write_text(escribir_texto_escenario(caso_demostracion()), encoding="utf-8")
    for tamano in Tamano:
        (carpeta / f"{tamano.name.lower()}_2026.json").write_text(
            escribir_texto_escenario(generar_escenario(tamano, 2026)), encoding="utf-8")

    base = SALIDA / "ejecuciones.db"
    base.unlink(missing_ok=True)
    inicio = perf_counter()
    configuracion = {
        "fecha": datetime.now().isoformat(timespec="seconds"), "python": sys.version, "sistema": platform.platform(),
        "procesador": os.environ.get("PROCESSOR_IDENTIFIER", platform.processor()), "nucleos_logicos": os.cpu_count(),
        "parametros_geneticos": asdict(PARAMETROS), "pesos": asdict(Pesos()),
        "semillas_escenario": SEMILLAS_ESCENARIO, "semillas_genetico": SEMILLAS_GENETICO,
        "repeticiones_paralelismo": REPETICIONES}
    paralelo = experimento_paralelo()
    funcional = experimento_funcional()
    algoritmos, control, curvas = experimento_algoritmos(Repositorio(base))
    configuracion["duracion_total_s"] = round(perf_counter() - inicio, 1)
    for nombre, filas in (("algoritmos", algoritmos), ("control_aleatorio", control), ("paralelismo", paralelo),
                          ("funcional", funcional)):
        guardar_csv(nombre, filas)
    (SALIDA / "resultados.json").write_text(json.dumps(
        {"configuracion": configuracion, "algoritmos": algoritmos, "control_aleatorio": control,
         "paralelismo": paralelo, "funcional": funcional, "curvas": curvas}, ensure_ascii=False, indent=1),
        encoding="utf-8")
    print(f"Listo en {configuracion['duracion_total_s']} s")


if __name__ == "__main__":  # indispensable con procesos en Windows
    main()
