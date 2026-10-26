"""
=============================================================================
NIDEC MOTORES REYNOSA - CONTROL DE CALIDAD AQL
Modelos Core y Permisos del Sistema (RBAC)
=============================================================================
"""

from django.db import models


class ModuloPermisos(models.Model):
    """
    Modelo representativo (managed = False) para registrar permisos granulares
    del sistema AQL en las tablas nativas auth_permission y django_content_type
    sin crear tablas adicionales en la base de datos MySQL.
    """

    class Meta:
        managed = False
        default_permissions = ()
        verbose_name = 'Permiso de Módulo AQL'
        verbose_name_plural = 'Permisos de Módulos AQL'
        permissions = [
            ('acceso_recepcion', 'Puede acceder al módulo de Recepción e Importación'),
            ('acceso_listado', 'Puede acceder al módulo de Listado de Inspección'),
            ('acceso_principal', 'Puede acceder al módulo Principal / Adm. Números'),
            ('acceso_activar', 'Puede activar lotes y prioridades de inspección'),
            ('acceso_reportes', 'Puede acceder al módulo de Reportes e Historial'),
            ('gestionar_cuentas', 'Puede administrar usuarios y roles del sistema'),
        ]
