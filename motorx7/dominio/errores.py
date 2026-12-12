"""Errores propios del sistema."""


class ErrorMotoRX7(Exception):
    """Error base. La interfaz atrapa este tipo y muestra el mensaje."""


class ErrorValidacion(ErrorMotoRX7):
    """Un dato no es válido. Guarda el campo y el motivo."""

    def __init__(self, campo: str, motivo: str) -> None:
        super().__init__(f"{campo}: {motivo}")
        self.campo = campo
        self.motivo = motivo


class ErrorOperacion(ErrorMotoRX7):
    """La operación no se puede hacer en este momento."""


class ErrorPersistencia(ErrorMotoRX7):
    """No se pudo leer o guardar un archivo o la base de datos."""
