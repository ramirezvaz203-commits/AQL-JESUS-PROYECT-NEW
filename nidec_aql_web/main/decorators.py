"""
=============================================================================
NIDEC MOTORES REYNOSA - CONTROL DE CALIDAD AQL
Decoradores de Seguridad y Control de Acceso RBAC
=============================================================================
"""

from functools import wraps
from django.contrib import messages
from django.shortcuts import redirect


def permiso_modulo_requerido(permiso_codename, redirect_url='main:index'):
    """
    Decorador para proteger vistas verificando permisos nativos de auth_permission:
    - 'acceso_listado': Listado e Inspección física AQL
    - 'acceso_principal': Módulo Principal y Adm. Números de Parte
    - 'acceso_activar': Activación y priorización de lotes
    - 'acceso_reportes': Historial y trazabilidad de calidad
    - 'gestionar_cuentas': Administración de usuarios y roles RBAC

    Superusuarios (is_superuser) poseen autorización universal automática.
    """
    def decorator(view_func):
        @wraps(view_func)
        def _wrapped_view(request, *args, **kwargs):
            if not request.user.is_authenticated:
                return redirect('main:login')

            full_perm = f'main.{permiso_codename}' if not permiso_codename.startswith('main.') else permiso_codename
            if request.user.has_perm(full_perm) or request.user.is_superuser:
                return view_func(request, *args, **kwargs)

            messages.error(
                request,
                f'Acceso denegado: Su cuenta no cuenta con el permiso requerido ({permiso_codename}).'
            )
            return redirect(redirect_url)
        return _wrapped_view
    return decorator

