"""
=============================================================================
NIDEC MOTORES REYNOSA - CONTROL DE CALIDAD AQL
Configuración de la Aplicación de Herramientas e Instrumentos (herramientas)
=============================================================================
"""

from django.apps import AppConfig


class HerramientasConfig(AppConfig):
    """Metadatos de configuración del módulo de Herramientas de Inspección Recibos."""
    default_auto_field = 'django.db.models.BigAutoField'
    name = 'herramientas'
    verbose_name = 'Catálogo y Disponibilidad de Herramientas'
