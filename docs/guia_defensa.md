# Guía de defensa

El docente puede preguntarle cualquier cosa a cualquier integrante. Cada quien prepara a fondo su parte (según la
propuesta) y todos deben poder responder las preguntas de abajo.

| Integrante | Archivos que debe dominar |
|---|---|
| David | `algoritmos/inicial.py`, `algoritmos/agenda.py`, `interfaz/` |
| Gabriel | `dominio/`, `persistencia/` |
| Austin | `reglas/`, `escenarios/generador.py` |
| Jefry | `algoritmos/genetico.py`, `algoritmos/aptitud.py` |
| Diego | `funcional/`, `paralelismo/` |

## Demostración (unos 8 minutos)

1. **Escenarios** → «Usar caso de demostración». Explicar: dos vehículos compiten por el elevador, el electricista solo
   trabaja de mañana y hay una cadena diagnóstico → reparación → inspección.
2. **Algoritmo inicial** → Ejecutar. Asigna las 5, con 120 min de retraso: los frenos (prioridad media) toman el elevador
   antes que el cambio de aceite, que vencía a las 10:00.
3. **Validar planificación** → cambiar el inicio de A002 a las 09:00 y su fin a las 10:00 → Validar. Aparece R05 dos
   veces, en el elevador y en la bahía general, con las actividades implicadas y el tramo exacto (09:00–10:00).
4. **Optimización genética** → Ejecutar. Retraso 0 con el mismo costo: hizo primero el trabajo corto.
5. **Comparación de resultados** → Comparar.
6. **Escenarios** → «Datos al azar» → generar Mediano, semilla 2026. **Secuencial y paralelo** → 1000 evaluaciones, 4 procesos. Repetir con
   el Pequeño y 100 evaluaciones para mostrar que ahí el paralelo pierde.
7. **Historial** → cerrar la aplicación, abrirla, mostrar E001 y usar «Ejecutar de nuevo».

## Preguntas probables

**¿Por qué el genético nunca es peor que el inicial?** Porque la solución inicial forma parte de la primera población y se
conserva el mejor individuo encontrado. Es por diseño; por eso el artículo incluye también una variante sin esa siembra.

**¿Quién garantiza que el plan es factible?** El motor de reglas, que es independiente de los algoritmos. El
decodificador construye planes válidos, pero cada individuo se valida igual.

**¿Entonces para qué sirve la penalización por violaciones?** Es una segunda barrera. Si se agrega una regla que el
decodificador desconoce, los planes que la violen reciben aptitud negativa. Hay una prueba que lo hace.

**¿Cómo evita la aptitud que convenga no asignar?** Una actividad pendiente cuenta como el peor caso en asignación,
retraso y costo.

**¿Por qué procesos y no hilos?** El trabajo es de CPU y el GIL permite ejecutar bytecode a un solo hilo a la vez.

**¿Por qué 8 procesos no dan 8×?** El equipo tiene 4 núcleos físicos con 8 hilos, hay que crear los procesos y copiarles
los datos, y al usar todos los núcleos baja la frecuencia del procesador.

**¿Qué tiene de lógico el motor si está en Python?** Cada regla declara qué es una violación y no en qué orden se revisa el
plan; el motor aplica cualquier conjunto de reglas. Lo que falta frente a Prolog es unificación y backtracking.

**¿Qué diferencia hay entre la versión funcional y la imperativa?** La imperativa usa acumuladores que cambian de valor;
la funcional compone funciones. Ninguna modifica la entrada. `agrupar_por` recorre los datos una vez por grupo, así que
cuesta más.

**¿Por qué hay actividades que nunca se asignan?** El generador incluye a propósito trabajos que piden «vehículos
híbridos», una habilidad que nadie tiene, para comprobar que el sistema explica el motivo.

**¿Qué pasa si desactivo un recurso ya usado?** Las ejecuciones guardadas conservan su copia del escenario. Las nuevas no
lo usan.

**¿Por qué a veces el genético no mejora nada?** En el Pequeño con semilla 2026 la solución inicial ya iguala la cota
superior: es óptima. `experimentos/cota.py` lo calcula.

**¿Y por qué mejora poco en el Grande?** Solo cierra cerca del 7 % de la distancia a la cota. El espacio de búsqueda crece
y la población y las generaciones son las mismas.

## Ejercicios para practicar

1. Agregar una regla que prohíba iniciar trabajos después de las 16:00.
2. Cambiar los pesos de la aptitud para que el costo pese 0,60 y explicar qué cambia.
3. Crear un ciclo desde la interfaz: en el caso de demostración, editar A003 para que espere a A005, y leer el mensaje.
4. Explicar línea por línea `Agenda.buscar` y `cruzar`.
