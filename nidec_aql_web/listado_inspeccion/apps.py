"""
=============================================================================
CONFIGURACIÓN DE LA APLICACIÓN: LISTADO E INSPECCIÓN AQL (listado_inspeccion)
=============================================================================
"""

from django.apps import AppConfig


class ListadoInspeccionConfig(AppConfig):
    """Metadatos de configuración del módulo de listado e inspección física AQL."""
    default_auto_field = 'django.db.models.BigAutoField'
    name = 'listado_inspeccion'
    verbose_name = 'Listado e Inspección de Calidad AQL'
