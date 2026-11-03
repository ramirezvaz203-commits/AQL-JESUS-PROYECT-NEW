"""
=============================================================================
CONFIGURACIÓN DE LA APLICACIÓN: RECEPCIÓN E IMPORTACIONES (recepcion)
=============================================================================
"""

from django.apps import AppConfig


class RecepcionConfig(AppConfig):
    """Metadatos de configuración de la app de recepción de materiales."""
    default_auto_field = 'django.db.models.BigAutoField'
    name = 'recepcion'
    verbose_name = 'Recepción e Importaciones'
