"""
=============================================================================
NIDEC MOTORES REYNOSA - CONTROL DE CALIDAD AQL
Modelos Core y Permisos del Sistema (RBAC)
=============================================================================
"""

from django.db import models
from django.contrib.auth.models import User
from django.db.models.signals import post_save
from django.dispatch import receiver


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
            ('acceso_herramientas', 'Puede acceder al módulo de Herramientas Disponibles'),
            ('gestionar_cuentas', 'Puede administrar usuarios y roles del sistema'),
        ]


class PerfilUsuario(models.Model):
    """
    Extensión del modelo de usuario nativo auth_user para vincular
    la Planta asignada al empleado (10 = Reynosa, 20 = Monterrey).
    Permite asociar y filtrar la operación con los números de parte de recepción.
    """
    PLANTA_REYNOSA = 10
    PLANTA_MONTERREY = 20

    PLANTA_CHOICES = [
        (PLANTA_REYNOSA, 'Planta Reynosa (10)'),
        (PLANTA_MONTERREY, 'Planta Monterrey (20)'),
    ]

    user = models.OneToOneField(
        User,
        on_delete=models.CASCADE,
        related_name='perfil',
        verbose_name='Usuario'
    )
    planta = models.IntegerField(
        choices=PLANTA_CHOICES,
        default=PLANTA_REYNOSA,
        verbose_name='Planta Asignada',
        help_text='10 = Planta Reynosa, 20 = Planta Monterrey'
    )

    class Meta:
        db_table = 'tbl_usuario_perfil'
        verbose_name = 'Perfil de Usuario'
        verbose_name_plural = 'Perfiles de Usuario'

    def __str__(self):
        return f"{self.user.username} - {self.get_planta_display()}"

    @property
    def nombre_planta(self):
        """Retorna el nombre legible de la planta ('Reynosa' o 'Monterrey') según el código numérico."""
        return 'Reynosa' if self.planta == self.PLANTA_REYNOSA else 'Monterrey'

    @property
    def codigo_planta_str(self):
        """Retorna el código de planta en formato cadena ('10' o '20')."""
        return str(self.planta)


@receiver(post_save, sender=User)
def asegurar_perfil_usuario(sender, instance, created, **kwargs):
    """
    Signal `post_save` conectado al modelo `auth.User`:
    Garantiza la creación automática de un registro `PerfilUsuario` con planta
    predeterminada (10 = Reynosa) cada vez que se da de alta un nuevo usuario.
    """
    if created:
        PerfilUsuario.objects.get_or_create(user=instance)

