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
    Decorador de seguridad para proteger vistas operativas verificando permisos
    nativos registrados en `auth_permission` bajo el ContentType `main.ModuloPermisos`:
    - 'acceso_recepcion': Recepción e importación de almacén (.xlsx / .xls)
    - 'acceso_listado': Listado de materiales e Inspección física AQL C=0
    - 'acceso_principal': Administración de Números de Parte, Tolerancias y Skip-Lot
    - 'acceso_activar': Activación y priorización de lotes en estación AQL
    - 'acceso_reportes': Consulta de historial, dictámenes y exportación de reportes
    - 'acceso_herramientas': Catálogo y disponibilidad de instrumentos en Inspección Recibos
    - 'gestionar_cuentas': Administración de usuarios, plantas y roles RBAC

    Nota técnica:
    Los superusuarios (`is_superuser=True`) poseen autorización universal automática.
    Si el usuario no está autenticado se redirige a `main:login`; si carece del permiso
    específico se muestra un mensaje de error y se redirige a `redirect_url`.
    """
    def decorator(view_func):
        @wraps(view_func)
        def _wrapped_view(request, *args, **kwargs):
            # 1. Validar sesión activa en django_session
            if not request.user.is_authenticated:
                return redirect('main:login')

            # 2. Normalizar el nombre completo del permiso ('main.<codename>')
            full_perm = f'main.{permiso_codename}' if not permiso_codename.startswith('main.') else permiso_codename

            # 3. Verificar permiso directo, por grupo (auth_group) o condición de superusuario
            if request.user.has_perm(full_perm) or request.user.is_superuser:
                return view_func(request, *args, **kwargs)

            # 4. Denegar acceso de forma controlada con retroalimentación visual
            messages.error(
                request,
                f'Acceso denegado: Su cuenta no cuenta con el permiso requerido ({permiso_codename}).'
            )
            return redirect(redirect_url)
        return _wrapped_view
    return decorator

