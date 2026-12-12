"""Experimentos del artículo. Se corre con:  python -m experimentos.ejecutar

1. Algoritmo inicial contra genético en el caso de demostración y en los tres tamaños.
2. Secuencial contra paralelo con 1, 2, 4 y 8 procesos.
3. Las tres operaciones funcionales contra sus versiones imperativas.

Guarda la configuración, los resultados (CSV y JSON) y las figuras en experimentos/resultados."""

from __future__ import annotations

import csv
import json
import os
import platform
import sys
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.patches
import matplotlib.pyplot as plt

from motorx7.algoritmos import ParametrosGeneticos, PlanificadorGenetico, PlanificadorInicial
from motorx7.escenarios import Tamano, generar_escenario
from motorx7.funcional import imperativas
from motorx7.funcional import transformaciones as funcional
from motorx7.paralelismo import ejecutar_paralelo, ejecutar_secuencial
from motorx7.persistencia import importar_escenario

CARPETA = Path(__file__).parent / "resultados"
SEMILLA = 2026
PARAMETROS = ParametrosGeneticos()  # los valores por defecto: 30, 40, 0.8, 0.2, 2, 2026
EVALUACIONES = 40
PROCESOS = [1, 2, 4, 8]
AZUL, NARANJA, GRIS = "#257de0", "#f47230", "#6b6b6b"


def escenarios():
    demo = importar_escenario((Path("datos/escenarios/demostracion.json")).read_text(encoding="utf-8"))
    return [("Demostración", demo)] + [(t.name.capitalize().replace("Pequeno", "Pequeño"), generar_escenario(t, SEMILLA))
                                       for t in Tamano]


def comparar_algoritmos(lista):
    filas, evoluciones = [], {}
    for nombre, escenario in lista:
        for planificador in (PlanificadorInicial(), PlanificadorGenetico(PARAMETROS)):
            print(f"  {nombre}: {planificador.nombre}…", flush=True)
            e = planificador.ejecutar(escenario)
            m = e.metricas
            filas.append({"escenario": nombre, "algoritmo": e.algoritmo, "actividades": len(escenario.actividades()),
                          "asignadas": m.asignadas, "pendientes": m.pendientes, "costo": m.costo,
                          "retraso_min": m.retraso, "violaciones": m.violaciones, "factible": m.factible,
                          "aptitud": round(m.aptitud, 4), "tiempo_s": round(m.tiempo, 3)})
            if e.evolucion:
                evoluciones[nombre] = e.evolucion
    return filas, evoluciones


def comparar_paralelismo(lista):
    filas = []
    for nombre, escenario in lista:
        semillas = [SEMILLA + i for i in range(EVALUACIONES)]
        secuencial = ejecutar_secuencial(escenario, semillas)
        for procesos in PROCESOS:
            print(f"  {nombre}: {procesos} procesos…", flush=True)
            paralelo = ejecutar_paralelo(escenario, semillas, procesos)
            filas.append({"escenario": nombre, "evaluaciones": EVALUACIONES, "procesos": procesos,
                          "secuencial_s": round(secuencial.segundos, 3), "paralelo_s": round(paralelo.segundos, 3),
                          "aceleracion": round(secuencial.segundos / paralelo.segundos, 2),
                          "equivalentes": secuencial.resultados == paralelo.resultados, "fallos": paralelo.fallos})
    return filas


def comparar_funcional(escenario):
    costos = [r.costo_hora for r in escenario.recursos()]
    return [
        {"operacion": "Filtrar recursos activos",
         "iguales": funcional.recursos_activos(escenario.recursos()) == imperativas.recursos_activos(escenario.recursos())},
        {"operacion": "Calcular costo total", "iguales": funcional.costo_total(costos) == imperativas.costo_total(costos)},
        {"operacion": "Agrupar actividades por prioridad",
         "iguales": funcional.actividades_por_prioridad(escenario.actividades())
         == imperativas.actividades_por_prioridad(escenario.actividades())},
    ]


def guardar_csv(nombre, filas):
    with open(CARPETA / nombre, "w", newline="", encoding="utf-8") as archivo:
        escritor = csv.DictWriter(archivo, fieldnames=list(filas[0]))
        escritor.writeheader()
        escritor.writerows(filas)


def figuras(algoritmos, evoluciones, paralelismo):
    plt.rcParams.update({"font.size": 10, "axes.spines.top": False, "axes.spines.right": False})

    # 1. Aptitud por escenario
    nombres = [f["escenario"] for f in algoritmos if f["algoritmo"] == PlanificadorInicial.nombre]
    inicial = [f["aptitud"] for f in algoritmos if f["algoritmo"] == PlanificadorInicial.nombre]
    genetico = [f["aptitud"] for f in algoritmos if f["algoritmo"] == PlanificadorGenetico.nombre]
    fig, ax = plt.subplots(figsize=(6, 3.2))
    x = range(len(nombres))
    barras_i = ax.bar([i - 0.2 for i in x], inicial, 0.38, color=AZUL, label="Algoritmo inicial")
    barras_g = ax.bar([i + 0.2 for i in x], genetico, 0.38, color=NARANJA, label="Algoritmo genético")
    ax.bar_label(barras_i, fmt="%.3f", fontsize=8)
    ax.bar_label(barras_g, fmt="%.3f", fontsize=8)
    ax.set_xticks(list(x), nombres)
    ax.set_ylim(0.6, 0.95)
    ax.set_ylabel("Aptitud (más alto es mejor)")
    ax.set_title("Aptitud del mejor plan por escenario (semilla 2026)")
    ax.legend(frameon=False, loc="upper left", ncol=2)
    fig.tight_layout()
    fig.savefig(CARPETA / "fig_aptitud.png", dpi=200)

    # 2. Evolución del genético en el escenario mediano
    evolucion = evoluciones["Mediano"]
    generaciones = [g["generacion"] for g in evolucion]
    fig, ax = plt.subplots(figsize=(6, 3.2))
    ax.plot(generaciones, [g["mejor"] for g in evolucion], color=NARANJA, linewidth=2)
    ax.plot(generaciones, [g["promedio"] for g in evolucion], color=AZUL, linewidth=2)
    ax.text(generaciones[-1], evolucion[-1]["mejor"], " mejor", color="black", va="bottom")
    ax.text(generaciones[-1], evolucion[-1]["promedio"], " promedio", color="black", va="top")
    inicial_mediano = next(f["aptitud"] for f in algoritmos
                           if f["escenario"] == "Mediano" and f["algoritmo"] == PlanificadorInicial.nombre)
    ax.axhline(inicial_mediano, color=GRIS, linestyle="--", linewidth=1)
    ax.text(1, inicial_mediano, "algoritmo inicial", color=GRIS, va="bottom", fontsize=8)
    ax.set_xlabel("Generación")
    ax.set_ylabel("Aptitud")
    ax.set_title("Evolución de la aptitud, escenario mediano")
    ax.set_xlim(0, generaciones[-1] + 8)
    fig.tight_layout()
    fig.savefig(CARPETA / "fig_evolucion.png", dpi=200)

    # 3. Aceleración según la cantidad de procesos
    fig, ax = plt.subplots(figsize=(6, 3.2))
    colores = {"Pequeño": AZUL, "Grande": NARANJA}
    for nombre, color in colores.items():
        filas = [f for f in paralelismo if f["escenario"] == nombre]
        ax.plot([f["procesos"] for f in filas], [f["aceleracion"] for f in filas], color=color, linewidth=2, marker="o")
        ax.text(filas[-1]["procesos"], filas[-1]["aceleracion"], f"  {nombre}", va="center")
    ax.axhline(1, color=GRIS, linestyle="--", linewidth=1)
    ax.text(5, 0.95, "igual que secuencial", color=GRIS, va="top", fontsize=8)
    ax.set_xticks(PROCESOS)
    ax.set_xlim(0.5, 10)
    ax.set_xlabel("Procesos")
    ax.set_ylabel("Aceleración (secuencial / paralelo)")
    ax.set_title(f"Aceleración con {EVALUACIONES} evaluaciones")
    fig.tight_layout()
    fig.savefig(CARPETA / "fig_aceleracion.png", dpi=200)


def figura_arquitectura():
    """Diagrama de capas: quién usa a quién."""
    fig, ax = plt.subplots(figsize=(6, 3.6))
    ax.set_xlim(0, 12)
    ax.set_ylim(0, 7.2)
    ax.axis("off")

    def caja(x, y, ancho, texto, paradigma="", color="#e8f1fc"):
        ax.add_patch(matplotlib.patches.FancyBboxPatch((x, y), ancho, 1.0, boxstyle="round,pad=0.05",
                                                       facecolor=color, edgecolor="#4a4a4a", linewidth=1))
        ax.text(x + ancho / 2, y + 0.62 if paradigma else y + 0.5, texto, ha="center", va="center", fontsize=9,
                fontweight="bold")
        if paradigma:
            ax.text(x + ancho / 2, y + 0.27, paradigma, ha="center", va="center", fontsize=7.5, color="#4a4a4a")

    def flecha(x1, y1, x2, y2):
        ax.annotate("", xy=(x2, y2), xytext=(x1, y1),
                    arrowprops={"arrowstyle": "->", "color": "#4a4a4a", "linewidth": 1})

    caja(3.5, 6.0, 5, "interfaz", "Streamlit", "#f2f2f2")
    caja(0.1, 4.1, 2.7, "escenarios", "generador con semilla", "#f2f2f2")
    caja(3.1, 4.1, 2.8, "algoritmos", "imperativo + genético", "#fde3d4")
    caja(6.2, 4.1, 2.7, "paralelismo", "procesos", "#fde3d4")
    caja(9.2, 4.1, 2.7, "persistencia", "SQLite y JSON", "#f2f2f2")
    caja(2.0, 2.2, 3.5, "reglas", "lógico / declarativo")
    caja(6.5, 2.2, 3.5, "funcional", "map, filter, reduce")
    caja(0.1, 0.2, 11.8, "dominio", "orientado a objetos: Recurso, Actividad, Escenario, Planificación")
    for x in (1.45, 4.5, 7.55, 10.55):
        flecha(6, 6.0, x, 5.15)
    flecha(4.2, 4.1, 3.75, 3.25)
    flecha(4.8, 4.1, 7.6, 3.25)
    flecha(7.2, 4.1, 4.8, 3.25)
    for x in (1.45, 10.55):
        flecha(x, 4.1, x, 1.25)
    flecha(3.75, 2.2, 3.75, 1.25)
    flecha(8.25, 2.2, 8.25, 1.25)
    ax.set_title("Capas de Plan MotoRX-7 (la flecha va de quien usa a quien es usado)", fontsize=9)
    fig.tight_layout()
    fig.savefig(CARPETA / "fig_arquitectura.png", dpi=200)


def main():
    if "--figuras" in sys.argv:  # solo vuelve a dibujar las figuras con los resultados guardados
        r = json.loads((CARPETA / "resultados.json").read_text(encoding="utf-8"))
        figuras(r["algoritmos"], r["evolucion"], r["paralelismo"])
        figura_arquitectura()
        return
    CARPETA.mkdir(exist_ok=True)
    configuracion = {"semilla": SEMILLA, "parametros_geneticos": vars(PARAMETROS), "evaluaciones": EVALUACIONES,
                     "procesos": PROCESOS, "python": platform.python_version(), "sistema": platform.platform(),
                     "nucleos": os.cpu_count()}
    (CARPETA / "configuracion.json").write_text(json.dumps(configuracion, indent=2, ensure_ascii=False), encoding="utf-8")
    lista = escenarios()

    print("1. Algoritmos", flush=True)
    algoritmos, evoluciones = comparar_algoritmos(lista)
    guardar_csv("algoritmos.csv", algoritmos)
    print("2. Paralelismo", flush=True)
    paralelismo = comparar_paralelismo([(n, e) for n, e in lista if n in ("Pequeño", "Grande")])
    guardar_csv("paralelismo.csv", paralelismo)
    print("3. Funcional", flush=True)
    funcionales = comparar_funcional(lista[2][1])
    guardar_csv("funcional.csv", funcionales)

    (CARPETA / "resultados.json").write_text(json.dumps(
        {"configuracion": configuracion, "algoritmos": algoritmos, "paralelismo": paralelismo,
         "funcional": funcionales, "evolucion": evoluciones}, indent=2, ensure_ascii=False), encoding="utf-8")
    figuras(algoritmos, evoluciones, paralelismo)
    figura_arquitectura()
    print("Listo. Resultados en", CARPETA)


if __name__ == "__main__":
    main()
