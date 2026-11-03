"""
=============================================================================
NIDEC MOTORES REYNOSA - CONTROL DE CALIDAD AQL
Configuración de la Aplicación Principal (main)
Gestiona autenticación por NMC, menú principal, temas y control de acceso RBAC.
=============================================================================
"""

from django.apps import AppConfig


class AppMainConfig(AppConfig):
    """Configuración de metadatos para el módulo central `main`."""
    default_auto_field = 'django.db.models.BigAutoField'
    name = 'main'
    verbose_name = 'Panel Central'
