# Plan MotoRX-7

Sistema para planificar los trabajos de un taller: decide **qué recursos** (mecánicos, equipos y bahías)
hacen **cada actividad** y **a qué hora**, sin romper ninguna regla del taller.

Proyecto final de SC-250 Paradigmas de Programación, Universidad Fidélitas.
Grupo: David, Gabriel, Austin, Jefry y Diego.

## Cómo correrlo

Requisitos: Python 3.12.

```powershell
cd C:\PlanMotoRX-7
python -m venv .venv                          # solo la primera vez
.\.venv\Scripts\python.exe -m pip install -r requirements.txt   # solo la primera vez
.\.venv\Scripts\python.exe -m streamlit run app.py
```

Se abre en el navegador (http://localhost:8501).

Para probarlo rápido: vaya a **Escenarios** y cargue `datos/escenarios/demostracion.json`. Luego corra el
**Algoritmo inicial**, después el **Algoritmo genético** y compárelos en **Comparación de resultados**.

## Pruebas y experimentos

```powershell
.\.venv\Scripts\python.exe -m pytest                    # 77 pruebas
.\.venv\Scripts\python.exe -m experimentos.ejecutar     # resultados del artículo (unos minutos)
```

Los resultados quedan en `experimentos/resultados/` (CSV, JSON y figuras).

## Qué paradigma está en cada carpeta

| Carpeta | Paradigma | Qué hace |
|---|---|---|
| `motorx7/dominio` | Orientado a objetos | Recursos, actividades, escenario y resultados |
| `motorx7/reglas` | Lógico / declarativo | Motor con 9 reglas que dice si un plan es válido |
| `motorx7/algoritmos` | Imperativo y heurístico | Algoritmo inicial (voraz) y algoritmo genético propio |
| `motorx7/funcional` | Funcional | Métricas con map, filter y reduce; comparación con versión imperativa |
| `motorx7/paralelismo` | Paralelo | Mismas evaluaciones en secuencial y con varios procesos |
| `motorx7/persistencia` | — | Guarda en SQLite y en archivos JSON |
| `motorx7/escenarios` | — | Genera talleres de prueba con semilla |
| `motorx7/interfaz` | — | Pantallas en Streamlit |

La explicación completa está en `docs/documentacion_tecnica.md`.
