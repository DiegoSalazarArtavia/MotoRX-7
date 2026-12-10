# Plan MotoRX-7

Sistema de planificación y optimización de recursos para el Taller Mecánico Seis Pistones (empresa ficticia).
Proyecto final de SC-250 Paradigmas de Programación, Universidad Fidélitas.

Asigna mecánicos, equipos y bahías a los servicios del taller respetando nueve restricciones duras, y compara una
heurística inicial con un algoritmo genético propio.

## Instalación (Windows, PowerShell)

Requiere Python 3.12 o superior.

```powershell
git clone https://github.com/DiegoSalazarArtavia/MotoRX-7.git
cd MotoRX-7
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
```

En Linux o macOS use `python3.12 -m venv .venv` y `.venv/bin/python` en lugar de `.\.venv\Scripts\python.exe`.

## Uso

```powershell
.\.venv\Scripts\python.exe -m streamlit run app.py
```

Se abre en <http://localhost:8501>. Los datos se guardan en `datos/motorx7.db`.

La página **Inicio** guía paso a paso. Recorrido completo, en el orden del menú:

1. **Escenarios**: «Usar caso de demostración», generar Pequeño, Mediano o Grande con una semilla, o crear un taller vacío.
2. **Recursos** y **Actividades**: consultar, crear, editar, desactivar o eliminar. «Guardar escenario», en el menú
   lateral, conserva los cambios.
3. **Algoritmo inicial**: ejecutar; el resultado se guarda con un ID (E001).
4. **Validar planificación**: se puede editar la tabla para provocar un conflicto y ver qué regla lo detecta.
5. **Optimización genética**: ajustar parámetros y ejecutar.
6. **Comparación de resultados**: elegir las dos ejecuciones.
7. **Secuencial y paralelo**: medir la misma carga en ambos modos.
8. **Análisis funcional**: métricas y equivalencia con la versión imperativa.
9. **Historial y persistencia**: reabrir, repetir, exportar o eliminar ejecuciones.

## Pruebas

```powershell
.\.venv\Scripts\python.exe -m pytest
```

La última salida completa está en [docs/evidencias/pytest.txt](docs/evidencias/pytest.txt).

## Experimentos del artículo

```powershell
.\.venv\Scripts\python.exe -m experimentos.ejecutar    # datos crudos en experimentos/resultados
.\.venv\Scripts\python.exe -m experimentos.figuras     # gráficos y resumen
.\.venv\Scripts\python.exe -m experimentos.cota        # cota superior de aptitud
```

Con las mismas semillas se repiten los planes, los costos y las aptitudes. Los tiempos dependen del equipo.

## Contenido

| Carpeta | Contenido |
|---|---|
| `motorx7/` | Código: dominio, reglas, algoritmos, funcional, paralelismo, persistencia, escenarios, interfaz |
| `tests/` | Pruebas automatizadas |
| `experimentos/` | Programas de medición y resultados |
| `datos/escenarios/` | Escenarios de ejemplo en JSON (se importan en Escenarios → Opciones avanzadas) |
| `docs/` | [Documentación técnica](docs/documentacion_tecnica.md), [guía de defensa](docs/guia_defensa.md), artículo y evidencias |

## Organización del equipo

| Integrante | Módulos |
|---|---|
| David Steven López Castillo | `algoritmos/inicial.py`, `algoritmos/agenda.py`, `interfaz/`, `app.py`, integración |
| Gabriel Alberto Sanabria Naranjo | `dominio/`, `persistencia/` |
| Austin Gabriel Badilla Valerio | `reglas/`, `escenarios/` |
| Jefry Ricardo Granados Baltodano | `algoritmos/genetico.py`, `algoritmos/aptitud.py` |
| Diego Alonso Salazar Artavia | `funcional/` (incluye la comparación), `paralelismo/` |

## Forma de trabajo con Git

1. Nadie trabaja directamente sobre `main`.
2. Cada integrante crea una rama para su trabajo: `git checkout -b nombre/tema`
   (por ejemplo `diego/funcional`).
3. Antes de subir cambios, correr `pytest` y verificar que todo pase.
4. Subir la rama (`git push -u origin nombre/tema`) y abrir un Pull Request hacia `main`.
5. Otro integrante revisa el Pull Request antes de integrarlo.
6. Las firmas de las funciones y clases compartidas (lo que recibe y lo que devuelve cada una)
   no se cambian sin avisar al grupo, porque otros módulos dependen de ellas.
