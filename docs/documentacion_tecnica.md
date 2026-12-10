# Documentación técnica

## 1. Arquitectura

Cada capa solo puede importar las que se indican. La prueba `test_dependencias_entre_capas` lo comprueba leyendo los
`import` de cada archivo.

| Capa | Responsabilidad | Puede usar |
|---|---|---|
| `dominio` | Recursos, actividades, escenario, planificación, errores | — |
| `reglas` | Motor declarativo y las nueve restricciones | dominio |
| `funcional` | Transformaciones puras, métricas, comparación | dominio |
| `escenarios` | Generador con semilla y caso de demostración | dominio |
| `persistencia` | JSON, CSV y SQLite | dominio |
| `algoritmos` | Heurística inicial, genético, aptitud | dominio, reglas, funcional |
| `paralelismo` | Modos secuencial y por procesos | dominio, algoritmos, persistencia (huellas) |
| `interfaz` | Páginas de Streamlit | todas |

## 2. Dónde está cada paradigma

| Paradigma | Archivo | Qué mirar |
|---|---|---|
| Orientado a objetos | `dominio/recursos.py`, `algoritmos/base.py` | `Recurso`, `Planificador`, `Regla` y `Tarea` son clases abstractas; cada subclase aporta su comportamiento. `Escenario` oculta sus colecciones. |
| Imperativo | `algoritmos/inicial.py`, `algoritmos/agenda.py` | Bucle que modifica una agenda paso a paso |
| Lógico/declarativo | `reglas/restricciones.py` | Cada regla enumera las soluciones de `violacion(...)` sobre una base de hechos |
| Funcional | `funcional/transformaciones.py` | `componer`, `filtrar`, `transformar`, `agrupar_por`, `reduce` |
| Genético | `algoritmos/genetico.py` | Operadores propios, sin bibliotecas de optimización |
| Paralelo | `paralelismo/evaluacion.py` | `ProcessPoolExecutor`, sin estado compartido |

## 3. Decisiones sobre los datos

- **Entidades inmutables.** Editar crea otra entidad validada. Por eso copiar un escenario solo exige copiar dos
  diccionarios, y una ejecución guardada no cambia si después se desactiva un recurso.
- **Tiempo.** Intervalos semiabiertos `[inicio, fin)`, hora local, resolución de un minuto. Una actividad que termina a
  las 10:00 no choca con otra que empieza a las 10:00.
- **Sin interrupciones.** Una actividad debe caber completa en un intervalo continuo: no se parte por el almuerzo.
- **Requisitos.** Cada uno indica tipo, habilidades y cantidad. Se necesita un recurso distinto por plaza; para
  decidirlo se usa emparejamiento bipartito (`emparejar`).
- **Capacidad.** Es el número máximo de actividades simultáneas del recurso.
- **Retraso.** Minutos de calendario entre la fecha límite y el fin; incluye noches. Es penalización, no violación.
- **Estado de las actividades.** Ejecutar un algoritmo produce una propuesta y no cambia el estado en el escenario.
  Así ambos algoritmos parten de los mismos datos. Solo se planifican las actividades pendientes.

## 4. Reglas

| Código | Restricción dura | Detecta |
|---|---|---|
| R01 | Integridad de referencias | Actividades o recursos inexistentes |
| R02 | Recurso activo | Uso de recursos inactivos |
| R03 | Habilidades compatibles | Recurso que no cumple ningún requisito, por tipo o habilidad |
| R04 | Disponibilidad completa | Intervalo no cubierto por el recurso |
| R05 | Capacidad simultánea | Tramo exacto en que se supera la capacidad y las actividades implicadas |
| R06 | Cantidad de recursos | Faltan, sobran o no cubren todas las plazas |
| R07 | Dependencias terminadas | Dependencia sin planificar o que termina después |
| R08 | Inicio permitido | Inicio anterior al mínimo |
| R09 | Ausencia de conflictos | Actividad asignada dos veces, recurso repetido, duración distinta, actividad completada o cancelada |

El enunciado nombra por separado «capacidad simultánea» e «inexistencia de conflictos». Aquí los choques de horario
entre actividades los detecta R05, y R09 cubre las contradicciones de una misma actividad.

**Agregar una regla** no exige tocar el motor:

```python
from motorx7.dominio import Incidencia
from motorx7.reglas import MotorReglas, ReglaDeclarativa

sin_tardes = ReglaDeclarativa(
    "X01", "Sin trabajos por la tarde", "violacion(S) :- asignada(S, A), inicio(S, I), I >= 12.",
    lambda h: (Incidencia("X01", "Inicia por la tarde", s.actividad_id) for s in h.asignaciones if s.inicio.hour >= 12))
motor = MotorReglas().con_regla(sin_tardes)
```

El texto de la cláusula es documentación; lo que se ejecuta es la función. Se eligió Python y no Prolog para no exigir
otra instalación ni traducir datos entre lenguajes. El costo es que no hay unificación ni búsqueda automática.

## 5. Algoritmo inicial

1. Toma las actividades pendientes y las ordena (prioridad, fecha límite, ID). Una actividad espera a que sus
   dependencias hayan sido procesadas.
2. Si tiene una causa insalvable (nadie posee la habilidad, dependencia sin asignar), queda pendiente con el motivo.
3. Busca el primer instante en que haya un recurso distinto libre para cada plaza durante toda la duración. Entre los
   libres prefiere el más barato.
4. Reserva, o la deja pendiente si no cabe en el horizonte.

Al final el motor de reglas valida el plan completo. El algoritmo nunca decide por sí mismo que es factible.

## 6. Algoritmo genético

- **Cromosoma:** una permutación de actividades y un gen por plaza. Gen 0: el más barato que esté libre. Gen k: esperar
  al k-ésimo recurso compatible en orden de costo. Si la preferencia no cabe en el horizonte, se ignora.
- **Población inicial:** la solución voraz, variantes mutadas de ella (mitad) y cromosomas aleatorios (mitad).
- **Selección:** torneo de 3. **Cruce:** de orden para la permutación y uniforme para las preferencias.
- **Mutación:** cambia de turno algunas actividades y sortea de nuevo algunas preferencias.
- **Reparación:** reordena para que las dependencias vayan antes.
- **Descarte:** cada individuo pasa por el motor de reglas; si tiene violaciones su aptitud es negativa y no puede ser
  élite.
- **Parada:** máximo de generaciones o 20 seguidas sin mejora.

Valores por defecto: población 40, generaciones 60, cruce 0,85, mutación 0,30, élite 2.

### Aptitud

Con `p` = peso de la prioridad (baja 1, media 2, alta 4, crítica 8):

```
F = 1 - (0,60·A + 0,25·R + 0,15·C)

A = Σ p de las actividades sin asignar / Σ p
R = Σ p · (1 si está sin asignar; si no, retraso / horizonte) / Σ p
C = Σ (costo máximo posible si está sin asignar; si no, su costo) / Σ costo máximo posible
```

**Por qué no premia dejar trabajo sin asignar:** una actividad pendiente recibe el peor valor en los tres términos. Si el
resto del plan no cambia, asignarla siempre sube F. Lo comprueba
`test_asignar_una_actividad_mas_siempre_mejora_la_aptitud`.

**Límite de esa garantía:** si el resto del plan sí cambia, F puede preferir un plan con una actividad de prioridad baja
menos a cambio de menos retraso en actividades importantes. Por eso la comparación informa esas diferencias aparte.

## 7. Paralelismo

Se usan procesos porque la carga es de CPU y el GIL impide que los hilos de CPython la repartan. Cada proceso recibe su
copia del escenario al arrancar y devuelve resultados; no se comparte estado. Las evaluaciones se envían en lotes. El
tiempo se mide con `time.perf_counter` e incluye crear y cerrar los procesos. La equivalencia compara aptitud y huella
SHA-256 del plan para cada semilla. Un fallo en una evaluación queda registrado y no detiene las demás.

## 8. Persistencia

SQLite con cuatro tablas: `escenarios`, `recursos`, `actividades` y `ejecuciones`. Cada guardado es una transacción.
Una ejecución guarda una copia del escenario, parámetros, semilla, plan, métricas, diagnóstico y evolución, junto con una
suma SHA-256 que permite detectar alteraciones al abrirla. Los ID (E001, S001) no se reutilizan.

Los escenarios se importan y exportan en JSON. Al importar se informan todos los errores encontrados y no se carga nada
si hay alguno.

## 9. Interfaz

`principal.py` arma el menú y muestra los errores del dominio. `pagina_inicio.py` guía al usuario, `paginas_datos.py`
administra escenarios, recursos y actividades, y `paginas_procesos.py` ejecuta y compara. `formularios.py` contiene las
conversiones y sugerencias (horarios predefinidos, siguiente ID, habilidades conocidas) sin usar Streamlit, para poder
probarlas aparte. Los formularios no validan por su cuenta: crean las entidades y muestran el error que estas lanzan.

## 10. Trazabilidad

| Requisito | Código | Pruebas |
|---|---|---|
| RF-01 | `dominio/recursos.py`, `dominio/escenario.py` | `test_dominio.py` |
| RF-02 | `dominio/actividades.py`, `dominio/grafos.py` | `test_dominio.py` |
| RF-03 | `reglas/` | `test_reglas.py` |
| RF-04 | `algoritmos/inicial.py` | `test_algoritmos.py` |
| RF-05 | `algoritmos/genetico.py`, `algoritmos/aptitud.py` | `test_algoritmos.py` |
| RF-06 | `funcional/` | `test_funcional_y_paralelo.py` |
| RF-07 | `paralelismo/` | `test_funcional_y_paralelo.py` |
| RF-08 | `escenarios/generador.py` | `test_escenarios_y_persistencia.py` |
| RF-09 | `funcional/metricas.py` | `test_algoritmos.py`, `test_interfaz.py` |
| RF-10 | `persistencia/` | `test_escenarios_y_persistencia.py` |
| RF-11 | `interfaz/`, `app.py` | `test_interfaz.py` |
