"""
=============================================================================
NIDEC MOTORES REYNOSA - CONTROL DE CALIDAD AQL
Comando de Gestión: Inicialización de Seguridad y Roles RBAC
=============================================================================
"""

from django.contrib.auth.models import Group, User
from django.core.management.base import BaseCommand
from main.views import ROLES_PREDEFINIDOS, asegurar_roles_y_permisos


class Command(BaseCommand):
    """
    Comando CLI (`python manage.py setup_seguridad`) encargado de:
    1. Registrar permisos modulares en `auth_permission`.
    2. Crear/sincronizar los roles operativos en `auth_group`.
    3. Crear la cuenta superadministradora inicial por NMC si aún no existe.
    """
    help = 'Inicializa grupos nativos (auth_group), asigna permisos (auth_permission) y crea usuario admin inicial si no existe.'

    def add_arguments(self, parser):
        parser.add_argument('--nmc', type=str, default='ADMIN01', help='NMC del administrador inicial')
        parser.add_argument('--password', type=str, default='Nidec2026*', help='Contraseña del administrador inicial')
        parser.add_argument('--nombre', type=str, default='Administrador Calidad', help='Nombre del administrador')

    def handle(self, *args, **options):
        self.stdout.write(self.style.NOTICE(">>> 1. Inicializando Roles en auth_group y permisos en auth_permission..."))
        asegurar_roles_y_permisos()

        for rol, perms in ROLES_PREDEFINIDOS.items():
            self.stdout.write(self.style.SUCCESS(f"  [OK] Rol verificado: '{rol}' ({len(perms)} permisos vinculados)"))

        nmc = options['nmc'].strip().upper()
        pwd = options['password']
        nombre = options['nombre']

        if not User.objects.filter(username=nmc).exists():
            admin_user = User.objects.create_superuser(
                username=nmc,
                email='calidad.reynosa@nidec.com',
                password=pwd,
                first_name=nombre
            )
            # Asignar también grupo Administrador
            grupo_admin = Group.objects.get(name='Administrador')
            admin_user.groups.add(grupo_admin)

            self.stdout.write(self.style.SUCCESS("\n>>> 2. Superusuario inicial creado exitosamente:"))
            self.stdout.write(self.style.WARNING(f"  * NMC (Usuario): {nmc}"))
            self.stdout.write(self.style.WARNING(f"  * Contrasena:    {pwd}"))
            self.stdout.write(self.style.WARNING(f"  * Permisos:      Superusuario + Rol Administrador"))
        else:
            self.stdout.write(self.style.NOTICE(f"\n>>> El usuario NMC '{nmc}' ya existe en auth_user."))

