"""
=============================================================================
CONFIGURACIÓN DE LA APLICACIÓN: REPORTES E HISTORIAL (reportes)
=============================================================================
"""

from django.apps import AppConfig


class ReportesConfig(AppConfig):
    """Metadatos de configuración del módulo de reportes e historial de calidad."""
    default_auto_field = 'django.db.models.BigAutoField'
    name = 'reportes'
    verbose_name = 'Reportes e Historial de Calidad'
