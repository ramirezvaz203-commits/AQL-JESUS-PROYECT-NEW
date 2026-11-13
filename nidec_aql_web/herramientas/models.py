"""
Modelos del módulo de Herramientas de Inspección Recibos.
Basado en el modelo maestro `class herramientas(models.Model)` (tabla `tbl_herramientas`).
"""
from django.db import connection
from adm_numeros.models import herramientas


def asegurar_esquema_herramientas():
    """
    Garantiza que la tabla `tbl_herramientas` cuente con las columnas de
    calibración y disponibilidad requeridas por el módulo.
    """
    columnas_esperadas = [
        ("gage_nid", "VARCHAR(100) NULL"),
        ("estado_cal", "VARCHAR(50) NULL"),
        ("ultima_cal", "DATE NULL"),
        ("proxima_cal", "DATE NULL"),
        ("tipo_cal", "VARCHAR(50) NULL"),
        ("condicion", "VARCHAR(50) NULL"),
        ("cantidad_disponible", "INT NOT NULL DEFAULT 1"),
    ]
    try:
        with connection.cursor() as cursor:
            for col_name, col_def in columnas_esperadas:
                cursor.execute(f"SHOW COLUMNS FROM tbl_herramientas LIKE %s", [col_name])
                if not cursor.fetchone():
                    cursor.execute(f"ALTER TABLE tbl_herramientas ADD COLUMN {col_name} {col_def}")
    except Exception:
        pass


__all__ = ['herramientas', 'asegurar_esquema_herramientas']

