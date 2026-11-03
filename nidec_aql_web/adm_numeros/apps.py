"""
=============================================================================
NIDEC MOTORES REYNOSA - CONTROL DE CALIDAD AQL
Configuración de la Aplicación de Administración de Números de Parte (adm_numeros)
=============================================================================
"""

from django.apps import AppConfig


class AdmNumerosConfig(AppConfig):
    """Metadatos de configuración del módulo de Administración de Números de Parte."""
    default_auto_field = 'django.db.models.BigAutoField'
    name = 'adm_numeros'
    verbose_name = 'Administración de Números de Parte'
