"""Resumen y figuras a partir de resultados.json.  Uso: python -m experimentos.figuras"""

from __future__ import annotations

import json
from pathlib import Path
from statistics import mean, median, stdev

import matplotlib

from motorx7.algoritmos import PlanificadorGenetico, PlanificadorInicial
from motorx7.escenarios import caso_demostracion

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402

SALIDA = Path(__file__).resolve().parent / "resultados"
AZUL, NARANJA, VERDE = "#257de0", "#f47230", "#00b894"
TINTA, GRIS = "#222222", "#666666"
TAMANOS = {"PEQUENO": "Pequeño", "MEDIANO": "Mediano", "GRANDE": "Grande"}


def coma(valor: float, decimales: int) -> str:
    return f"{valor:.{decimales}f}".replace(".", ",")


def resumir(datos: dict) -> dict:
    """Primero se promedian las semillas del genético en cada escenario; luego, los escenarios."""
    def por_escenario(tamano: str, variante: str, metrica: str) -> dict[int, float]:
        filas = [f for f in datos["algoritmos"] if f["tamano"] == tamano and f["variante"] == variante]
        return {s: mean(f[metrica] for f in filas if f["semilla_escenario"] == s)
                for s in sorted({f["semilla_escenario"] for f in filas})}

    algoritmos = {}
    for tamano in TAMANOS:
        algoritmos[tamano] = {}
        for metrica in ("asignadas", "costo", "retraso_min", "retrasadas", "utilizacion", "recursos_usados",
                        "violaciones", "aptitud", "tiempo_s"):
            a, b = por_escenario(tamano, "inicial", metrica), por_escenario(tamano, "genetico", metrica)
            diferencias = [b[s] - a[s] for s in a]
            algoritmos[tamano][metrica] = {"inicial": mean(a.values()), "genetico": mean(b.values()),
                                           "diferencia": mean(diferencias), "desviacion": stdev(diferencias)}
        corridas = [f for f in datos["algoritmos"] if f["tamano"] == tamano and f["variante"] == "genetico"]
        inicial = por_escenario(tamano, "inicial", "aptitud")
        algoritmos[tamano]["corridas"] = len(corridas)
        algoritmos[tamano]["mejoran"] = sum(f["aptitud"] > inicial[f["semilla_escenario"]] + 1e-9 for f in corridas)
        algoritmos[tamano]["factibles"] = sum(f["factible"] for f in corridas)
        algoritmos[tamano]["generaciones"] = mean(f["generaciones"] for f in corridas)

    aleatoria = {s: mean(f["aptitud"] for f in datos["control_aleatorio"] if f["semilla_escenario"] == s)
                 for s in inicial}
    ablacion = {"Inicial": por_escenario("MEDIANO", "inicial", "aptitud"), "Búsqueda aleatoria": aleatoria,
                "AG sin siembra": por_escenario("MEDIANO", "genetico_sin_siembra", "aptitud"),
                "AG con siembra": por_escenario("MEDIANO", "genetico", "aptitud")}

    paralelo = []
    for carga, evaluaciones in dict.fromkeys((f["carga"], f["evaluaciones"]) for f in datos["paralelismo"]):
        filas = [f for f in datos["paralelismo"] if (f["carga"], f["evaluaciones"]) == (carga, evaluaciones)]
        tiempos = {p: median(f["tiempo_s"] for f in filas if f["procesos"] == p)
                   for p in sorted({f["procesos"] for f in filas})}
        paralelo.append({"carga": carga, "evaluaciones": evaluaciones, "tiempos": tiempos,
                         "aceleracion": {p: tiempos[1] / t for p, t in tiempos.items()},
                         "equivalentes": all(f["equivalentes"] for f in filas),
                         "fallos": sum(f["fallos"] for f in filas)})
    return {"configuracion": datos["configuracion"], "algoritmos": algoritmos, "ablacion": ablacion,
            "paralelismo": paralelo, "funcional": datos["funcional"],
            "demo": [f for f in datos["algoritmos"] if f["tamano"] == "DEMO"]}


def _ejes(ancho: float = 3.5, alto: float = 2.4):
    figura, ejes = plt.subplots(figsize=(ancho, alto), layout="constrained")
    ejes.spines[["top", "right"]].set_visible(False)
    ejes.spines[["left", "bottom"]].set_color("#bbbbbb")
    ejes.grid(axis="y", color="#e6e6e6", linewidth=0.6)
    ejes.set_axisbelow(True)
    ejes.tick_params(colors=GRIS, labelsize=7.5, length=0)
    ejes.yaxis.set_major_formatter(lambda v, _: f"{v:g}".replace(".", ","))
    return figura, ejes


def _guardar(figura, nombre: str) -> None:
    figura.savefig(SALIDA / f"{nombre}.png", dpi=300)
    plt.close(figura)


def figura_evolucion(datos: dict) -> None:
    """Mejora media del mejor individuo respecto al algoritmo inicial del mismo escenario."""
    curvas = datos["curvas"]
    inicial = {f"{f['tamano']}-{f['semilla_escenario']}": f["aptitud"] for f in datos["algoritmos"]
               if f["variante"] == "inicial"}
    figura, ejes = _ejes()
    for (tamano, nombre), color, estilo in zip(TAMANOS.items(), (AZUL, NARANJA, VERDE), ("-", "--", "-.")):
        propias = [(c, inicial[clave]) for clave, c in curvas.items() if clave.startswith(tamano + "-")]
        largo = max(len(c) for c, _ in propias)
        # Una corrida detenida antes conserva su última aptitud.
        serie = [mean(100 * (c[min(g, len(c) - 1)]["mejor"] - base) for c, base in propias) for g in range(largo)]
        ejes.plot(range(largo), serie, color=color, linestyle=estilo, linewidth=1.8, label=nombre)
        ejes.annotate(nombre, (largo - 1, serie[-1]), xytext=(4, 0), textcoords="offset points", fontsize=7.5,
                      va="center", color=TINTA)
    ejes.set_xlim(0, 76)
    ejes.set_xticks(range(0, 61, 10))
    ejes.set_xlabel("Generación", fontsize=8, color=TINTA)
    ejes.set_ylabel("Mejora sobre la inicial (× 100)", fontsize=8, color=TINTA)
    ejes.set_ylim(bottom=0)
    figura.legend(fontsize=7, frameon=False, loc="outside upper center", ncols=3, handlelength=3)
    _guardar(figura, "fig_evolucion")


def figura_ablacion(ablacion: dict) -> None:
    figura, ejes = _ejes(alto=2.1)
    for n, (nombre, valores) in enumerate(ablacion.items()):
        puntos = list(valores.values())
        ejes.scatter(puntos, [n] * len(puntos), s=22, color=AZUL, alpha=0.55, linewidths=0,
                     label="Un escenario" if not n else None)
        ejes.scatter([mean(puntos)], [n], s=70, marker="|", color=TINTA, linewidths=2, label="Media" if not n else None)
        ejes.annotate(coma(mean(puntos), 4), (mean(puntos), n), xytext=(0, 8), textcoords="offset points", ha="center",
                      fontsize=7, color=TINTA)
    ejes.set_yticks(range(len(ablacion)), list(ablacion))
    ejes.set_ylim(-0.5, len(ablacion) - 0.3)
    ejes.grid(axis="y", visible=False)
    ejes.grid(axis="x", color="#e6e6e6", linewidth=0.6)
    ejes.xaxis.set_major_formatter(lambda v, _: coma(v, 2))
    ejes.set_xlabel("Aptitud, escenarios medianos", fontsize=8, color=TINTA)
    figura.legend(fontsize=7, frameon=False, loc="outside upper right", ncols=2)
    _guardar(figura, "fig_ablacion")


def figura_aceleracion(paralelo: list[dict]) -> None:
    figura, ejes = _ejes(alto=2.7)
    grupos = [f"{p['carga'].replace(', ', chr(10))}\n× {p['evaluaciones']}" for p in paralelo]
    tonos = ("#84b9f3", "#338ced", "#0e3d7e")
    for n, (procesos, tono) in enumerate(zip((2, 4, 8), tonos)):
        valores = [p["aceleracion"][procesos] for p in paralelo]
        barras = ejes.bar([g + (n - 1) * 0.28 for g in range(len(grupos))], valores, 0.25, color=tono,
                          label=f"{procesos} procesos")
        ejes.bar_label(barras, [coma(v, 1) for v in valores], fontsize=6, color=TINTA, padding=1)
    ejes.axhline(1, color=TINTA, linewidth=0.9, linestyle=":")
    ejes.set_xticks(range(len(grupos)), grupos, fontsize=6)
    ejes.set_ylabel("Aceleración (×)", fontsize=8, color=TINTA)
    figura.legend(fontsize=7, frameon=False, loc="outside upper center", ncols=3)
    _guardar(figura, "fig_aceleracion")


def figura_arquitectura() -> None:
    """Capas: cada módulo solo usa módulos de filas inferiores."""
    filas = [[("interfaz", "Streamlit")], [("paralelismo", "procesos")],
             [("algoritmos", "imperativo, genético"), ("persistencia", "SQLite, JSON, CSV")],
             [("reglas", "declarativo"), ("funcional", "funciones puras"), ("escenarios", "semilla")],
             [("dominio", "orientado a objetos, entidades inmutables")]]
    figura, ejes = plt.subplots(figsize=(3.5, 2.5), layout="constrained")
    for nivel, fila in enumerate(filas):
        ancho = 1 / len(fila)
        for n, (modulo, detalle) in enumerate(fila):
            ejes.add_patch(plt.Rectangle((n * ancho + 0.008, -nivel), ancho - 0.016, 0.84, facecolor="#cce3fd",
                                         edgecolor="#257de0", linewidth=0.8))
            ejes.text((n + 0.5) * ancho, 0.56 - nivel, modulo, ha="center", va="center", fontsize=8, weight="bold",
                      color=TINTA)
            ejes.text((n + 0.5) * ancho, 0.24 - nivel, detalle, ha="center", va="center", fontsize=6.5, color=TINTA)
    ejes.set_xlim(0, 1)
    ejes.set_ylim(-len(filas) + 0.95, 0.9)
    ejes.axis("off")
    _guardar(figura, "fig_arquitectura")


def figura_demostracion() -> None:
    """Se recalcula: el caso es determinista dada la semilla por defecto."""
    escenario = caso_demostracion()
    filas = {"R004": "Elevador", "R001": "Mec. de frenos", "R003": "Mec. general", "R002": "Electricista"}
    figura, paneles = plt.subplots(2, 1, figsize=(3.5, 3.0), layout="constrained", sharex=True)
    for ejes, planificador, titulo in zip(paneles, (PlanificadorInicial(), PlanificadorGenetico()),
                                          ("Algoritmo inicial", "Algoritmo genético")):
        for s in planificador.ejecutar(escenario).plan.asignaciones:
            for n, recurso in enumerate(filas):
                if recurso in s.recursos:
                    inicio = s.inicio.hour + s.inicio.minute / 60
                    destacada = s.actividad_id == "A002"
                    ejes.barh(n, s.intervalo.minutos / 60, left=inicio, height=0.68, edgecolor="white",
                              color=NARANJA if destacada else "#b6d5f8")
                    ejes.text(inicio + s.intervalo.minutos / 120, n, s.actividad_id, ha="center", va="center",
                              fontsize=5.5 if s.intervalo.minutos < 60 else 6.5, color=TINTA)
        ejes.axvline(10, color=TINTA, linewidth=1, linestyle="--")
        ejes.set_yticks(range(len(filas)), list(filas.values()))
        ejes.invert_yaxis()
        ejes.set_title(titulo, fontsize=8, color=TINTA, loc="left")
        ejes.tick_params(colors=GRIS, labelsize=7, length=0)
        ejes.spines[["top", "right", "left"]].set_visible(False)
        ejes.set_xticks(range(8, 15), [f"{h}:00" for h in range(8, 15)])
    _guardar(figura, "fig_demo")


def main() -> None:
    plt.rcParams["font.family"] = "DejaVu Sans"
    datos = json.loads((SALIDA / "resultados.json").read_text(encoding="utf-8"))
    resumen = resumir(datos)
    (SALIDA / "resumen.json").write_text(json.dumps(resumen, ensure_ascii=False, indent=1), encoding="utf-8")
    figura_arquitectura()
    figura_demostracion()
    figura_evolucion(datos)
    figura_ablacion(resumen["ablacion"])
    figura_aceleracion(resumen["paralelismo"])
    print(json.dumps({k: v for k, v in resumen.items() if k != "configuracion"}, ensure_ascii=False, indent=1))


if __name__ == "__main__":
    main()
