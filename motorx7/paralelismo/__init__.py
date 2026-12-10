"""Comparación de ejecución secuencial y paralela."""

from .evaluacion import (
    ComparacionParalela,
    EvaluarCromosoma,
    Medicion,
    ReplicaGenetica,
    Tarea,
    comparar_modos,
    ejecutar_paralelo,
    ejecutar_secuencial,
)

__all__ = ["ComparacionParalela", "EvaluarCromosoma", "Medicion", "ReplicaGenetica", "Tarea", "comparar_modos",
           "ejecutar_paralelo", "ejecutar_secuencial"]
