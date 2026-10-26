"""
=============================================================================
VISTAS: HISTORIAL Y REGISTRO DE INSPECCIONES - NIDEC AQL
Consulta histórica de lotes inspeccionados y modificación de dictámenes
(Aceptado / Rechazado / Desviaciones) en tblrec_registros.
=============================================================================
"""

import re
from datetime import datetime
from django.conf import settings
from django.shortcuts import render, get_object_or_404
from django.http import JsonResponse
from django.views.decorators.http import require_POST
from django.core.paginator import Paginator, EmptyPage, PageNotAnInteger
from django.db.models import Q
from django.contrib.auth.decorators import login_required
from django.contrib.admin.models import LogEntry, CHANGE
from django.contrib.contenttypes.models import ContentType
from main.decorators import permiso_modulo_requerido
from reportes.models import RegistroInspeccion
from listado_inspeccion.views_impresion import imprimir_etiqueta_ajax as imprimir_etiqueta_servicio


def parse_int_or_none(val):
    """
    Convierte una cadena a entero de manera segura extrayendo los dígitos.
    Evita errores de tipo en columnas MySQL int(11).
    """
    if val is None:
        return None
    val_str = str(val).strip()
    if not val_str:
        return None
    digits = re.sub(r'\D', '', val_str)
    if digits:
        try:
            return int(digits)
        except (ValueError, TypeError):
            return None
    return None


def obtener_usuario_actual(request):
    """
    Obtiene el nombre de usuario autenticado o desde la sesión,
    con fallback a 'Supervisor de Calidad'.
    """
    user = getattr(request, 'user', None)
    if user and getattr(user, 'is_authenticated', False):
        return user.username

    session = getattr(request, 'session', None)
    if session and hasattr(session, 'get'):
        user_sess = session.get('usuario_autenticado')
        if user_sess:
            return user_sess

    return 'Supervisor de Calidad'


@login_required(login_url='main:login')
@permiso_modulo_requerido('acceso_reportes')
def listado_registros_view(request):
    """
    Renderiza la tabla de historial y trazabilidad de lotes inspeccionados.
    Permite filtrar por lote, número de parte, inspector, número de OR y estado.
    Incluye métricas rápidas (KPIs) y modal para modificar el estado del lote.
    """
    # 1. Base Queryset ordenado por el ID más reciente
    registros = RegistroInspeccion.objects.all().order_by('-id_registro')

    # 2. Métricas globales rápidas (KPIs)
    total_registros = registros.count()
    total_aceptados = registros.filter(Q(estado__iexact='ACEPTADO') | Q(estado__iexact='APROBADO')).count()
    total_rechazados = registros.filter(estado__iexact='RECHAZADO').count()
    total_desviaciones = registros.filter(num_desviacion__isnull=False).exclude(num_desviacion=0).count()

    # 3. Capturar filtros enviados por GET
    f_lote = request.GET.get('lote', '').strip()
    f_parte = request.GET.get('num_parte', '').strip()
    f_inspector = request.GET.get('inspector', '').strip()
    f_or = request.GET.get('num_or', '').strip()
    f_estado = request.GET.get('estado', '').strip()

    # 4. Aplicar filtros dinámicos
    if f_lote:
        registros = registros.filter(lote__icontains=f_lote)
    if f_parte:
        registros = registros.filter(num_parte__icontains=f_parte)
    if f_inspector:
        registros = registros.filter(inspector__icontains=f_inspector)
    if f_or:
        val_or = parse_int_or_none(f_or)
        if val_or is not None:
            registros = registros.filter(num_or=val_or)
        else:
            registros = registros.none()
    if f_estado:
        if f_estado.upper() == 'ACEPTADO':
            registros = registros.filter(Q(estado__iexact='ACEPTADO') | Q(estado__iexact='APROBADO'))
        elif f_estado.upper() == 'RECHAZADO':
            registros = registros.filter(estado__iexact='RECHAZADO')
        else:
            registros = registros.filter(estado__iexact=f_estado)

    # 5. Paginación de resultados (30 por página para óptimo rendimiento)
    paginator = Paginator(registros, 30)
    page_number = request.GET.get('page', 1)
    try:
        registros_paginados = paginator.page(page_number)
    except PageNotAnInteger:
        registros_paginados = paginator.page(1)
    except EmptyPage:
        registros_paginados = paginator.page(paginator.num_pages)

    usuario_actual = obtener_usuario_actual(request)
    ip_impresora = getattr(settings, 'IP_IMPRESORA_ZEBRA', '10.112.137.70')
    puerto_impresora = getattr(settings, 'PUERTO_IMPRESORA_ZEBRA', 9100)

    context = {
        'registros': registros_paginados,
        'total_registros': total_registros,
        'total_aceptados': total_aceptados,
        'total_rechazados': total_rechazados,
        'total_desviaciones': total_desviaciones,
        'f_lote': f_lote,
        'f_parte': f_parte,
        'f_inspector': f_inspector,
        'f_or': f_or,
        'f_estado': f_estado,
        'usuario_actual': usuario_actual,
        'ip_impresora': ip_impresora,
        'puerto_impresora': puerto_impresora,
    }

    return render(request, 'reportes/listado_registros.html', context)


@require_POST
def modificar_estado_ajax(request):
    """
    Endpoint AJAX para modificar el estado (dictamen) de una inspección ya concluida.
    Permite cambiar entre ACEPTADO / RECHAZADO, actualizar Núm. Desviación,
    Núm. OR, Núm. SCAR y registrar la justificación y usuario que autorizó.
    """
    id_registro = request.POST.get('id_registro', '').strip()
    nuevo_estado = request.POST.get('nuevo_estado', '').strip().upper()
    num_desviacion = request.POST.get('num_desviacion', '').strip()
    num_or = request.POST.get('num_or', '').strip()
    num_scar = request.POST.get('num_scar', '').strip()
    motivo = request.POST.get('motivo', '').strip()
    autorizado_por = request.POST.get('autorizado_por', '').strip()

    if not id_registro:
        return JsonResponse({
            'status': 'error',
            'message': 'No se recibió el identificador del registro de inspección.'
        }, status=400)

    # Normalizar valores aceptados
    if nuevo_estado in ['APROBADO', 'ACEPTADO']:
        nuevo_estado = 'ACEPTADO'
    elif nuevo_estado == 'RECHAZADO':
        nuevo_estado = 'RECHAZADO'
    else:
        return JsonResponse({
            'status': 'error',
            'message': f'Estado "{nuevo_estado}" no es válido. Debe ser ACEPTADO o RECHAZADO.'
        }, status=400)

    try:
        registro = RegistroInspeccion.objects.get(pk=id_registro)
    except RegistroInspeccion.DoesNotExist:
        return JsonResponse({
            'status': 'error',
            'message': f'No existe ningún registro de inspección con ID #{id_registro}.'
        }, status=404)

    estado_anterior = (registro.estado or 'DESCONOCIDO').strip().upper()

    # Usuario que ejecuta la modificación
    if not autorizado_por:
        autorizado_por = obtener_usuario_actual(request)

    # Actualizar estado
    registro.estado = nuevo_estado

    # Sanitizar y asignar números enteros
    int_dev = parse_int_or_none(num_desviacion)
    int_or = parse_int_or_none(num_or)
    int_scar = parse_int_or_none(num_scar)

    if int_dev is not None:
        registro.num_desviacion = int_dev
    elif request.POST.get('limpiar_desviacion') == '1':
        registro.num_desviacion = None

    if int_or is not None:
        registro.num_or = int_or

    if int_scar is not None:
        registro.num_scar = int_scar

    # Registrar nota de trazabilidad en el campo descripcion (máx 50 caracteres en BD)
    if motivo:
        nota = f"Mod:{autorizado_por[:8]} {motivo}"[:50]
    else:
        nota = f"Mod:{autorizado_por[:8]} {estado_anterior[:3]}->{nuevo_estado[:3]}"[:50]

    registro.descripcion = nota

    try:
        registro.save()

        # Trazabilidad nativa en django_admin_log
        if request.user.is_authenticated:
            try:
                ct = ContentType.objects.get_for_model(registro)
                LogEntry.objects.log_action(
                    user_id=request.user.id,
                    content_type_id=ct.pk,
                    object_id=str(registro.pk),
                    object_repr=f"Lote {registro.lote} (Parte {registro.num_parte})",
                    action_flag=CHANGE,
                    change_message=f"Dictamen modificado de {estado_anterior} a {nuevo_estado}. Autorizado: {autorizado_por}. {nota}"
                )
            except Exception:
                pass
    except Exception as e:
        return JsonResponse({
            'status': 'error',
            'message': f'Error al guardar en la base de datos: {str(e)}'
        }, status=500)

    return JsonResponse({
        'status': 'success',
        'message': f'Inspección #{registro.id_registro} (Lote: {registro.lote}) actualizada exitosamente de "{estado_anterior}" a "{nuevo_estado}".',
        'registro': {
            'id_registro': registro.id_registro,
            'lote': registro.lote,
            'num_parte': registro.num_parte,
            'estado': registro.estado,
            'num_desviacion': registro.num_desviacion or '---',
            'num_or': registro.num_or or '---',
            'num_scar': registro.num_scar or '---',
            'descripcion': registro.descripcion,
            'autorizado_por': autorizado_por
        }
    })


@login_required(login_url='main:login')
@permiso_modulo_requerido('acceso_reportes')
@require_POST
def imprimir_etiqueta_reportes_ajax(request):
    """
    Endpoint AJAX para reimpresión de etiquetas Zebra FIR-004 desde el módulo de Reportes.
    Reutiliza la lógica de listado_inspeccion.views_impresion y audita en django_admin_log.
    """
    resp = imprimir_etiqueta_servicio(request)

    # Si la impresión fue exitosa y el usuario está autenticado, registrar en trazabilidad
    if request.user.is_authenticated and resp.status_code == 200:
        try:
            import json
            data = json.loads(resp.content.decode('utf-8'))
            if data.get('status') == 'success':
                lote = request.POST.get('lote', '').strip()
                cantidad = request.POST.get('cantidad', '1')
                registro = RegistroInspeccion.objects.filter(lote=lote).first()
                if registro:
                    ct = ContentType.objects.get_for_model(registro)
                    LogEntry.objects.log_action(
                        user_id=request.user.id,
                        content_type_id=ct.pk,
                        object_id=str(registro.pk),
                        object_repr=f"Lote {registro.lote} (Parte {registro.num_parte})",
                        action_flag=CHANGE,
                        change_message=f"Reimpresión de {cantidad} etiqueta(s) Zebra FIR-004 autorizada por {request.user.username}."
                    )
        except Exception:
            pass

    return resp

