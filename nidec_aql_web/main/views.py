"""
=============================================================================
NIDEC MOTORES REYNOSA - CONTROL DE CALIDAD AQL
Vistas del Núcleo del Sistema: Autenticación, Dashboard y Gestión RBAC
=============================================================================
"""

from django.contrib import messages
from django.contrib.admin.models import LogEntry, ADDITION, CHANGE, DELETION
from django.contrib.auth import authenticate, login as auth_login, logout as auth_logout
from django.contrib.auth.decorators import login_required
from django.contrib.auth.models import Group, Permission, User
from django.contrib.contenttypes.models import ContentType
from django.core.paginator import Paginator, EmptyPage, PageNotAnInteger
from django.db import transaction
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.views.decorators.http import require_http_methods

from main.models import ModuloPermisos, PerfilUsuario
from nidec_aql_web.timezone_utils import convertir_a_hora_local


# -----------------------------------------------------------------------------
# HELPER: INICIALIZACIÓN DE ROLES (auth_group) Y PERMISOS (auth_permission)
# -----------------------------------------------------------------------------
ROLES_PREDEFINIDOS = {
    'Almacen': [
        'acceso_recepcion', 'acceso_reportes', 'acceso_herramientas'
    ],
    'Auditor': [
        'acceso_listado', 'acceso_activar', 'acceso_reportes', 'acceso_herramientas'
    ],
    'Gerente/Supervisor': [
        'acceso_recepcion', 'acceso_listado', 'acceso_activar',
        'acceso_principal', 'acceso_reportes', 'acceso_herramientas'
    ],
    'Administrador': [
        'acceso_recepcion', 'acceso_listado', 'acceso_activar',
        'acceso_principal', 'acceso_reportes', 'acceso_herramientas', 'gestionar_cuentas'
    ],
}

MAPA_MIGRACION_ROLES_LEGACY = {
    'Supervisor_Calidad': 'Gerente/Supervisor',
    'Auditor_Calidad': 'Auditor',
    'Consulta_Reportes': 'Almacen',
}


def asegurar_roles_y_permisos():
    """
    Verifica que todos los permisos modulares (incluyendo acceso_herramientas)
    existan en auth_permission, migra nombres de grupos legacy si existen y
    sincroniza los 4 roles predefinidos en auth_group.
    """
    try:
        ct = ContentType.objects.get_for_model(ModuloPermisos)
        for codename, name in ModuloPermisos._meta.permissions:
            Permission.objects.get_or_create(
                codename=codename,
                content_type=ct,
                defaults={'name': name}
            )
    except Exception:
        pass

    # Migrar grupos antiguos a los 4 nuevos nombres si existían en BD
    for rol_viejo, rol_nuevo in MAPA_MIGRACION_ROLES_LEGACY.items():
        grp_viejo = Group.objects.filter(name=rol_viejo).first()
        if grp_viejo:
            grp_nuevo, _ = Group.objects.get_or_create(name=rol_nuevo)
            for u in grp_viejo.user_set.all():
                u.groups.add(grp_nuevo)
            grp_viejo.delete()

    for rol_nombre, codenames in ROLES_PREDEFINIDOS.items():
        grupo, _ = Group.objects.get_or_create(name=rol_nombre)
        perms = Permission.objects.filter(codename__in=codenames, content_type__app_label='main')
        if perms.exists():
            grupo.permissions.set(perms)


def registrar_trazabilidad(user, target_object, action_flag, mensaje):
    """
    Registra de forma segura un evento de auditoría en la tabla django_admin_log
    utilizando el modelo nativo LogEntry de Django (compatible con Django 5.x/6.x).
    """
    try:
        content_type = ContentType.objects.get_for_model(target_object)
        LogEntry.objects.create(
            user_id=user.pk if user and user.is_authenticated else None,
            content_type_id=content_type.pk,
            object_id=str(target_object.pk),
            object_repr=str(target_object),
            action_flag=action_flag,
            change_message=mensaje
        )
    except Exception:
        # Fallback silencioso para no interrumpir el flujo operacional
        pass


# -----------------------------------------------------------------------------
# 1. LOGIN PERSONALIZADO (NMC Y CONTRASEÑA)
# -----------------------------------------------------------------------------
def login_view(request):
    """
    Inicio de sesión corporativo estricto por NMC (Número de Empleado) y Contraseña.
    Utiliza auth_user.username como almacén del NMC y genera sesiones en django_session.
    """
    if request.user.is_authenticated:
        return redirect('main:index')

    if request.method == 'POST':
        nmc = request.POST.get('nmc', '').strip().upper()
        password = request.POST.get('password', '').strip()
        next_url = request.POST.get('next') or request.GET.get('next') or reverse('main:index')

        if not nmc or not password:
            messages.error(request, 'Debe ingresar tanto el NMC (Número de Empleado) como su Contraseña.')
            return render(request, 'main/login.html', {'nmc': nmc, 'next': next_url})

        # Autenticación nativa contra auth_user
        user = authenticate(request, username=nmc, password=password)

        if user is not None:
            if not user.is_active:
                messages.error(
                    request,
                    f'La cuenta asociada al NMC "{nmc}" está desactivada. Contacte al Administrador de Calidad.'
                )
                return render(request, 'main/login.html', {'nmc': nmc, 'next': next_url})

            # Iniciar sesión nativa en django_session
            auth_login(request, user)

            # Trazabilidad: Registrar acceso en django_admin_log
            registrar_trazabilidad(
                user=user,
                target_object=user,
                action_flag=CHANGE,
                mensaje=f'Inicio de sesión exitoso en la plataforma AQL. Auditor: {user.get_full_name() or user.username}'
            )

            messages.success(
                request,
                f'Bienvenido al Sistema AQL, {user.first_name or user.username}.'
            )
            return redirect(next_url)
        else:
            messages.error(
                request,
                'Credenciales inválidas. Verifique su NMC y contraseña.'
            )
            return render(request, 'main/login.html', {'nmc': nmc, 'next': next_url})

    next_url = request.GET.get('next', '')
    return render(request, 'main/login.html', {'next': next_url})


# -----------------------------------------------------------------------------
# 2. LOGOUT / CIERRE DE SESIÓN
# -----------------------------------------------------------------------------
def logout_view(request):
    """
    Cierra la sesión del usuario, la elimina de django_session y audita el cierre.
    """
    if request.user.is_authenticated:
        usuario_actual = request.user
        registrar_trazabilidad(
            user=usuario_actual,
            target_object=usuario_actual,
            action_flag=CHANGE,
            mensaje=f'Cierre de sesión finalizado para NMC {usuario_actual.username}.'
        )
        auth_logout(request)
        messages.info(request, 'Ha cerrado su sesión de manera segura.')

    return redirect('main:login')


# -----------------------------------------------------------------------------
# 3. MENÚ PRINCIPAL Y DASHBOARD (CON FILTRADO RBAC DE MÓDULOS)
# -----------------------------------------------------------------------------
@login_required(login_url='main:login')
def index_view(request):
    """
    Dashboard y Menú Central con control de permisos nativos sobre cada módulo:
    - Listado de Inspección (acceso_listado)
    - Módulo Principal / Adm. Números (acceso_principal)
    - Activar Lotes / Prioridades (acceso_activar)
    - Reportes e Historial (acceso_reportes)
    - Gestión de Cuentas (gestionar_cuentas)
    """
    user = request.user
    asegurar_roles_y_permisos()

    # Verificación de permisos nativos (heredados por auth_group o auth_user_user_permissions)
    permisos_modulos = {
        'recepcion': user.has_perm('main.acceso_recepcion') or user.is_superuser,
        'listado': user.has_perm('main.acceso_listado') or user.is_superuser,
        'principal': user.has_perm('main.acceso_principal') or user.is_superuser,
        'activar': user.has_perm('main.acceso_activar') or user.has_perm('main.acceso_listado') or user.is_superuser,
        'reportes': user.has_perm('main.acceso_reportes') or user.is_superuser,
        'herramientas': user.has_perm('main.acceso_herramientas') or user.is_superuser,
        'gestionar_cuentas': user.has_perm('main.gestionar_cuentas') or user.is_staff or user.is_superuser,
    }

    # Nombre para mostrar y Planta asignada
    nombre_mostrar = user.get_full_name() or user.username
    perfil = getattr(user, 'perfil', None)
    planta_codigo = perfil.planta if perfil else 10
    planta_nombre = 'Reynosa' if planta_codigo == 10 else 'Monterrey'

    context = {
        'auditor_nombre': nombre_mostrar,
        'auditor_nmc': user.username,
        'auditor_planta': planta_nombre,
        'auditor_planta_codigo': planta_codigo,
        'permisos': permisos_modulos,
        'user': user,
    }

    return render(request, 'main/index.html', context)


# -----------------------------------------------------------------------------
# 4. GESTOR DE CUENTAS Y CONTROL RBAC (auth_user, auth_group, auth_permission)
# -----------------------------------------------------------------------------
@login_required(login_url='main:login')
def gestion_cuentas_view(request):
    """
    Panel administrativo para crear y gestionar usuarios, asignando roles
    en auth_group, permisos modulares en auth_permission y planta asignada (PerfilUsuario).
    """
    # Restricción estricta de acceso al panel
    if not (request.user.has_perm('main.gestionar_cuentas') or request.user.is_staff or request.user.is_superuser):
        messages.error(request, 'No tiene autorización para administrar las cuentas de usuario del sistema.')
        return redirect('main:index')

    # Garantizar grupos predeterminados
    asegurar_roles_y_permisos()

    if request.method == 'POST':
        action = request.POST.get('action', 'crear')

        # -----------------------------------------------------------------
        # A. CREACIÓN DE NUEVO USUARIO
        # -----------------------------------------------------------------
        if action == 'crear':
            nmc = request.POST.get('nmc', '').strip().upper()
            first_name = request.POST.get('first_name', '').strip()
            last_name = request.POST.get('last_name', '').strip()
            email = request.POST.get('email', '').strip()
            password = request.POST.get('password', '').strip()
            rol_id = request.POST.get('rol_id')
            planta_req = request.POST.get('planta', '10')
            planta_val = int(planta_req) if str(planta_req) in ['10', '20'] else 10

            # Permisos de módulos vía Checkboxes
            perm_recepcion = 'perm_recepcion' in request.POST
            perm_listado = 'perm_listado' in request.POST
            perm_principal = 'perm_principal' in request.POST
            perm_reportes = 'perm_reportes' in request.POST
            perm_herramientas = 'perm_herramientas' in request.POST
            perm_admin = 'perm_admin' in request.POST

            # Validaciones básicas
            if not nmc or not password:
                messages.error(request, 'El campo NMC y la Contraseña son obligatorios.')
                return redirect('main:gestion_cuentas')

            if User.objects.filter(username__iexact=nmc).exists():
                messages.error(request, f'El NMC "{nmc}" ya se encuentra registrado en el sistema.')
                return redirect('main:gestion_cuentas')

            with transaction.atomic():
                # 1. Crear usuario en auth_user
                nuevo_usuario = User.objects.create_user(
                    username=nmc,
                    email=email,
                    password=password,
                    first_name=first_name,
                    last_name=last_name,
                    is_active=True,
                    is_staff=perm_admin  # Permite acceso al admin si tiene rol administrativo
                )

                # 2. Vincular PerfilUsuario con Planta asignada (10 = Reynosa, 20 = Monterrey)
                perfil_user, _ = PerfilUsuario.objects.get_or_create(user=nuevo_usuario)
                perfil_user.planta = planta_val
                perfil_user.save()

                # 3. Recolectar codenames seleccionados por casillas
                codenames_seleccionados = []
                if perm_recepcion:
                    codenames_seleccionados.append('acceso_recepcion')
                if perm_listado:
                    codenames_seleccionados.append('acceso_listado')
                    codenames_seleccionados.append('acceso_activar')
                if perm_principal:
                    codenames_seleccionados.append('acceso_principal')
                if perm_reportes:
                    codenames_seleccionados.append('acceso_reportes')
                if perm_herramientas:
                    codenames_seleccionados.append('acceso_herramientas')
                if perm_admin:
                    codenames_seleccionados.append('gestionar_cuentas')

                # 4. Asignar Grupo en auth_group (solo si coincide con los accesos seleccionados)
                grupo = None
                if rol_id:
                    try:
                        cand_grupo = Group.objects.get(pk=rol_id)
                        grupo_perms = set(cand_grupo.permissions.values_list('codename', flat=True))
                        # Si no se omitió ningún permiso del grupo, se asocia el grupo
                        if set(codenames_seleccionados).issuperset(grupo_perms):
                            grupo = cand_grupo
                            nuevo_usuario.groups.add(grupo)
                    except Group.DoesNotExist:
                        grupo = None

                # 5. Asignar Permisos Directos en auth_user_user_permissions
                permisos_qs = Permission.objects.filter(
                    codename__in=codenames_seleccionados,
                    content_type__app_label='main'
                )
                nuevo_usuario.user_permissions.set(permisos_qs)

                # 6. Trazabilidad: Registrar en django_admin_log
                modulos_str = ', '.join([c.replace('acceso_', '').capitalize() for c in codenames_seleccionados]) or 'Sin módulos'
                rol_str = grupo.name if grupo else 'Personalizado'
                planta_str = "Reynosa (10)" if planta_val == 10 else "Monterrey (20)"
                mensaje_log = (
                    f'Creación de usuario NMC: {nuevo_usuario.username} ({nuevo_usuario.get_full_name()}). '
                    f'Planta: {planta_str}. Rol: {rol_str}. Módulos asignados: [{modulos_str}].'
                )
                registrar_trazabilidad(
                    user=request.user,
                    target_object=nuevo_usuario,
                    action_flag=ADDITION,
                    mensaje=mensaje_log
                )

            messages.success(request, f'Usuario NMC "{nuevo_usuario.username}" creado exitosamente (Planta: {planta_str}).')
            return redirect('main:gestion_cuentas')

        # -----------------------------------------------------------------
        # B. ACTUALIZACIÓN DE USUARIO EXISTENTE
        # -----------------------------------------------------------------
        elif action == 'editar':
            user_id = request.POST.get('user_id')
            target_user = get_object_or_404(User, pk=user_id)

            first_name = request.POST.get('first_name', '').strip()
            last_name = request.POST.get('last_name', '').strip()
            email = request.POST.get('email', '').strip()
            new_password = request.POST.get('new_password', '').strip()
            rol_id = request.POST.get('rol_id')
            planta_req = request.POST.get('planta', '10')
            planta_val = int(planta_req) if str(planta_req) in ['10', '20'] else 10

            perm_recepcion = 'perm_recepcion' in request.POST
            perm_listado = 'perm_listado' in request.POST
            perm_principal = 'perm_principal' in request.POST
            perm_reportes = 'perm_reportes' in request.POST
            perm_herramientas = 'perm_herramientas' in request.POST
            perm_admin = 'perm_admin' in request.POST

            with transaction.atomic():
                target_user.first_name = first_name
                target_user.last_name = last_name
                target_user.email = email
                target_user.is_staff = perm_admin

                if new_password:
                    target_user.set_password(new_password)

                target_user.save()

                # Actualizar Planta asignada en PerfilUsuario
                perfil_user, _ = PerfilUsuario.objects.get_or_create(user=target_user)
                perfil_user.planta = planta_val
                perfil_user.save()

                # Preparar permisos específicos de casillas
                codenames_seleccionados = []
                if perm_recepcion:
                    codenames_seleccionados.append('acceso_recepcion')
                if perm_listado:
                    codenames_seleccionados.append('acceso_listado')
                    codenames_seleccionados.append('acceso_activar')
                if perm_principal:
                    codenames_seleccionados.append('acceso_principal')
                if perm_reportes:
                    codenames_seleccionados.append('acceso_reportes')
                if perm_herramientas:
                    codenames_seleccionados.append('acceso_herramientas')
                if perm_admin:
                    codenames_seleccionados.append('gestionar_cuentas')

                # Actualizar grupo: solo asociar si se envió rol_id Y los permisos no omiten los del grupo
                target_user.groups.clear()
                grupo = None
                if rol_id:
                    try:
                        cand_grupo = Group.objects.get(pk=rol_id)
                        grupo_perms = set(cand_grupo.permissions.values_list('codename', flat=True))
                        if set(codenames_seleccionados).issuperset(grupo_perms):
                            grupo = cand_grupo
                            target_user.groups.add(grupo)
                    except Group.DoesNotExist:
                        grupo = None

                permisos_qs = Permission.objects.filter(
                    codename__in=codenames_seleccionados,
                    content_type__app_label='main'
                )
                target_user.user_permissions.set(permisos_qs)

                modulos_str = ', '.join([c.replace('acceso_', '').capitalize() for c in codenames_seleccionados]) or 'Sin módulos'
                planta_str = "Reynosa (10)" if planta_val == 10 else "Monterrey (20)"
                mensaje_log = (
                    f'Actualización de datos y permisos para NMC: {target_user.username}. '
                    f'Planta: {planta_str}. Rol: {grupo.name if grupo else "Personalizado"}. Módulos: [{modulos_str}].'
                )
                if new_password:
                    mensaje_log += ' Contraseña restablecida.'

                registrar_trazabilidad(
                    user=request.user,
                    target_object=target_user,
                    action_flag=CHANGE,
                    mensaje=mensaje_log
                )

            messages.success(request, f'Usuario NMC "{target_user.username}" actualizado correctamente (Planta: {planta_str}).')
            return redirect('main:gestion_cuentas')

        # -----------------------------------------------------------------
        # C. ELIMINACIÓN DE USUARIO (VÍA POST EN GESTIÓN DE CUENTAS)
        # -----------------------------------------------------------------
        elif action == 'eliminar':
            user_id = request.POST.get('user_id')
            return eliminar_usuario_view(request, user_id)

    # Consulta de usuarios para el listado
    usuarios = User.objects.all().select_related('perfil').prefetch_related('groups', 'user_permissions').order_by('-date_joined')
    grupos = Group.objects.all().order_by('name')

    # Preparar resumen de permisos y planta por cada usuario para la tabla
    usuarios_data = []
    for u in usuarios:
        user_all_perms = u.get_all_permissions()
        grupo_obj = u.groups.first()
        rol_id = grupo_obj.id if grupo_obj else ''
        rol_nombre = grupo_obj.name if grupo_obj else 'Personalizado'

        perfil = getattr(u, 'perfil', None)
        planta_cod = perfil.planta if perfil else 10
        planta_nom = 'Reynosa' if planta_cod == 10 else 'Monterrey'
        planta_display = '10 - Reynosa' if planta_cod == 10 else '20 - Monterrey'

        usuarios_data.append({
            'obj': u,
            'rol_id': rol_id,
            'grupo_principal': rol_nombre,
            'planta_codigo': planta_cod,
            'planta_nombre': planta_nom,
            'planta_display': planta_display,
            'has_recepcion': ('main.acceso_recepcion' in user_all_perms) or u.is_superuser,
            'has_listado': ('main.acceso_listado' in user_all_perms) or u.is_superuser,
            'has_principal': ('main.acceso_principal' in user_all_perms) or u.is_superuser,
            'has_reportes': ('main.acceso_reportes' in user_all_perms) or u.is_superuser,
            'has_herramientas': ('main.acceso_herramientas' in user_all_perms) or u.is_superuser,
            'has_admin': ('main.gestionar_cuentas' in user_all_perms) or u.is_staff or u.is_superuser,
        })

    # Consulta de Trazabilidad: entradas en django_admin_log con paginación
    logs_qs = LogEntry.objects.select_related('user', 'content_type').order_by('-action_time')
    total_logs = logs_qs.count()

    # Paginación para registro de auditoría (por defecto 10 por página)
    log_per_page_str = request.GET.get('log_per_page', '10').strip()
    try:
        log_per_page = int(log_per_page_str)
        if log_per_page not in [5, 10, 25, 50]:
            log_per_page = 10
    except (ValueError, TypeError):
        log_per_page = 10

    log_paginator = Paginator(logs_qs, log_per_page)
    log_page_number = request.GET.get('log_page') or request.GET.get('page') or 1
    try:
        logs_paginados = log_paginator.page(log_page_number)
    except PageNotAnInteger:
        logs_paginados = log_paginator.page(1)
    except EmptyPage:
        logs_paginados = log_paginator.page(log_paginator.num_pages)

    # Convertir action_time (almacenado en UTC) a hora local de planta (America/Monterrey)
    for log_entry in logs_paginados.object_list:
        if log_entry.action_time:
            log_entry.action_time = convertir_a_hora_local(log_entry.action_time)

    try:
        log_page_range = log_paginator.get_elided_page_range(
            number=logs_paginados.number,
            on_each_side=2,
            on_ends=1
        )
    except Exception:
        log_page_range = log_paginator.page_range

    total_reynosa = PerfilUsuario.objects.filter(planta=10).count()
    total_monterrey = PerfilUsuario.objects.filter(planta=20).count()

    context = {
        'usuarios_data': usuarios_data,
        'grupos': grupos,
        'logs_recientes': logs_paginados,
        'log_page_range': log_page_range,
        'log_per_page': log_per_page,
        'total_logs': total_logs,
        'total_usuarios': usuarios.count(),
        'usuarios_activos': usuarios.filter(is_active=True).count(),
        'total_reynosa': total_reynosa,
        'total_monterrey': total_monterrey,
    }

    return render(request, 'main/gestion_cuentas.html', context)


# -----------------------------------------------------------------------------
# 5. ACTIVAR / DESACTIVAR USUARIO (TOGGLE STATUS)
# -----------------------------------------------------------------------------
@login_required(login_url='main:login')
@require_http_methods(['POST'])
def toggle_usuario_status_view(request, user_id):
    """
    Alterna el estado is_active de un usuario (Inhabilitar / Habilitar acceso)
    y lo registra en la trazabilidad de django_admin_log.
    """
    if not (request.user.has_perm('main.gestionar_cuentas') or request.user.is_staff or request.user.is_superuser):
        messages.error(request, 'No tiene autorización para modificar el estado de usuarios.')
        return redirect('main:index')

    target_user = get_object_or_404(User, pk=user_id)

    # Evitar que un usuario se desactive a sí mismo
    if target_user.pk == request.user.pk:
        messages.error(request, 'No puede desactivar su propia cuenta en sesión activa.')
        return redirect('main:gestion_cuentas')

    target_user.is_active = not target_user.is_active
    target_user.save()

    estado_str = 'Activada' if target_user.is_active else 'Desactivada'
    mensaje_log = f'Cuenta de usuario {target_user.username} {estado_str} por {request.user.username}.'

    registrar_trazabilidad(
        user=request.user,
        target_object=target_user,
        action_flag=CHANGE,
        mensaje=mensaje_log
    )

    messages.success(request, f'La cuenta del NMC "{target_user.username}" ahora está {estado_str}.')
    return redirect('main:gestion_cuentas')


# -----------------------------------------------------------------------------
# 6. ELIMINAR USUARIO PERMANENTEMENTE
# -----------------------------------------------------------------------------
@login_required(login_url='main:login')
@require_http_methods(['POST'])
def eliminar_usuario_view(request, user_id):
    """
    Elimina permanentemente una cuenta de usuario en auth_user y registra la auditoría.
    Evita que el usuario actual se elimine a sí mismo y protege al único superadministrador.
    """
    if not (request.user.has_perm('main.gestionar_cuentas') or request.user.is_staff or request.user.is_superuser):
        messages.error(request, 'No tiene autorización para eliminar cuentas de usuario.')
        return redirect('main:index')

    target_user = get_object_or_404(User, pk=user_id)

    # Protección 1: Evitar que el usuario activo se elimine a sí mismo
    if target_user.pk == request.user.pk:
        messages.error(request, 'No puede eliminar su propia cuenta mientras tiene una sesión activa.')
        return redirect('main:gestion_cuentas')

    # Protección 2: Evitar eliminar al único superadministrador del sistema
    if target_user.is_superuser and User.objects.filter(is_superuser=True).count() <= 1:
        messages.error(request, 'Operación denegada: no es posible eliminar al único superadministrador del sistema.')
        return redirect('main:gestion_cuentas')

    username_eliminado = target_user.username
    nombre_completo = target_user.get_full_name() or username_eliminado
    perfil = getattr(target_user, 'perfil', None)
    planta_str = perfil.get_planta_display() if perfil else 'Sin planta asignada'

    with transaction.atomic():
        # Registrar trazabilidad antes de eliminar
        registrar_trazabilidad(
            user=request.user,
            target_object=target_user,
            action_flag=DELETION,
            mensaje=f'Baja permanente de cuenta de usuario NMC: {username_eliminado} ({nombre_completo}), {planta_str}. Ejecutado por: {request.user.username}.'
        )
        target_user.delete()

    messages.success(
        request,
        f'La cuenta asociada al NMC "{username_eliminado}" ({nombre_completo}) ha sido eliminada permanentemente del sistema.'
    )
    return redirect('main:gestion_cuentas')
