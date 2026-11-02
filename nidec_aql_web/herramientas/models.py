"""
Modelos del módulo de Herramientas de Inspección Recibos.
Basado en el modelo maestro `class herramientas(models.Model)` (tabla `tbl_herramientas`).
"""
from django.db import connection
from adm_numeros.models import herramientas


def asegurar_esquema_herramientas():
    """
    Garantiza que la tabla `tbl_herramientas` cuente con la columna
    `cantidad_disponible` para almacenar las unidades disponibles en el
    área de inspección recibos.
    """
    try:
        with connection.cursor() as cursor:
            cursor.execute("SHOW COLUMNS FROM tbl_herramientas LIKE 'cantidad_disponible'")
            existe = cursor.fetchone()
            if not existe:
                cursor.execute(
                    "ALTER TABLE tbl_herramientas "
                    "ADD COLUMN cantidad_disponible INT NOT NULL DEFAULT 1"
                )
    except Exception:
        pass


__all__ = ['herramientas', 'asegurar_esquema_herramientas']

