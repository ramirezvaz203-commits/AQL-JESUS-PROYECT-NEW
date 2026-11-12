"""
=============================================================================
NIDEC MOTORES REYNOSA - CONTROL DE CALIDAD AQL
Decoradores de Seguridad y Control de Acceso RBAC
=============================================================================
"""

from functools import wraps
from django.contrib import messages
from django.http import JsonResponse
from django.shortcuts import redirect


def es_gerente_o_supervisor(user_or_request):
    """
    Verifica si el usuario actual pertenece al rol de Gerente/Supervisor,
    Administrador o si posee privilegios de superusuario.
    Acepta tanto un objeto HttpRequest como un objeto User.
    """
    if hasattr(user_or_request, 'user'):
        user = user_or_request.user
        request = user_or_request
    else:
        user = user_or_request
        request = None

    grupos_permitidos = {
        'gerente/supervisor',
        'gerente',
        'supervisor',
        'gerentes',
        'supervisores',
        'administrador',
        'administradores',
        'admin',
        'supervisor_calidad',
    }

    if user and getattr(user, 'is_authenticated', False):
        if getattr(user, 'is_superuser', False):
            return True
        user_groups = {g.name.strip().lower() for g in user.groups.all()}
        if bool(user_groups & grupos_permitidos):
            return True

    # Respaldo para usuarios autenticados mediante sesión
    if request and hasattr(request, 'session'):
        username = request.session.get('usuario_autenticado')
        if username:
            from django.contrib.auth.models import User
            u = User.objects.filter(username__iexact=username).first()
            if u:
                if u.is_superuser:
                    return True
                user_groups = {g.name.strip().lower() for g in u.groups.all()}
                if bool(user_groups & grupos_permitidos):
                    return True

    return False


def requiere_gerente_o_supervisor(view_func):
    """
    Decorador para proteger vistas y endpoints AJAX que solo deben ser ejecutados
    por usuarios pertenecientes al rol Gerente/Supervisor o Administrador.
    Si la solicitud proviene de AJAX o API JSON, retorna JsonResponse con código 403.
    """
    @wraps(view_func)
    def _wrapped_view(request, *args, **kwargs):
        # 1. Validar autenticación
        es_autenticado = (
            getattr(request.user, 'is_authenticated', False) or
            bool(hasattr(request, 'session') and request.session.get('usuario_autenticado'))
        )
        if not es_autenticado:
            if request.headers.get('x-requested-with') == 'XMLHttpRequest' or request.path.startswith('/reportes/api/'):
                return JsonResponse({
                    'status': 'error',
                    'message': 'Autenticación requerida. Por favor inicie sesión.'
                }, status=401)
            return redirect('main:login')

        # 2. Validar pertenencia a los grupos autorizados
        if not es_gerente_o_supervisor(request):
            if request.headers.get('x-requested-with') == 'XMLHttpRequest' or request.path.startswith('/reportes/api/'):
                return JsonResponse({
                    'status': 'error',
                    'message': 'Acceso denegado: La acción de modificación está restringida exclusivamente para el grupo de Gerentes y Supervisores.'
                }, status=403)

            messages.error(
                request,
                'Acceso denegado: La acción de modificación está restringida para el grupo de Gerentes y Supervisores.'
            )
            return redirect('reportes:listado')

        return view_func(request, *args, **kwargs)
    return _wrapped_view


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

