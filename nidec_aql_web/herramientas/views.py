"""
=============================================================================
VISTAS: CATÁLOGO Y DISPONIBILIDAD DE HERRAMIENTAS - NIDEC AQL
Módulo para visualizar herramientas e instrumentos de medición disponibles
en el área de Inspección Recibos, basado en `class herramientas(models.Model)`.
Permite agregar herramientas nuevas, personalizar su descripción y actualizar
la cantidad disponible en el área de inspección recibos.
=============================================================================
"""

import json
from django.shortcuts import render
from django.http import JsonResponse
from django.views.decorators.http import require_POST
from django.views.decorators.csrf import ensure_csrf_cookie
from django.contrib.auth.decorators import login_required
from django.core.paginator import Paginator
from django.db.models import Sum
from django.contrib.admin.models import LogEntry, ADDITION, CHANGE, DELETION
from django.contrib.contenttypes.models import ContentType

from main.decorators import permiso_modulo_requerido
from .models import herramientas, asegurar_esquema_herramientas


@login_required(login_url='main:login')
@permiso_modulo_requerido('acceso_herramientas')
@ensure_csrf_cookie
def panel_herramientas_view(request):
    """
    Renderiza el panel principal de Herramientas Disponibles en el área de
    Inspección Recibos con indicadores KPI, búsqueda, filtros y paginación.
    """
    asegurar_esquema_herramientas()

    q = request.GET.get('q', '').strip()
    filtro_disp = request.GET.get('disponibilidad', 'TODOS').strip().upper()

    qs_base = herramientas.objects.exclude(descripcion__isnull=True).exclude(descripcion='')

    # KPIs Globales sobre el catálogo
    total_herramientas = qs_base.count()
    agregado_unidades = qs_base.aggregate(total_unidades=Sum('cantidad_disponible'))
    total_unidades_disponibles = agregado_unidades.get('total_unidades') or 0
    total_con_stock = qs_base.filter(cantidad_disponible__gt=0).count()
    total_sin_stock = qs_base.filter(cantidad_disponible__lte=0).count()

    # Filtros de búsqueda
    qs = qs_base.order_by('descripcion', 'id_herramienta')
    if q:
        qs = qs.filter(descripcion__icontains=q)

    if filtro_disp == 'DISPONIBLES':
        qs = qs.filter(cantidad_disponible__gt=0)
    elif filtro_disp == 'AGOTADAS':
        qs = qs.filter(cantidad_disponible__lte=0)

    paginator = Paginator(qs, 25)
    page_number = request.GET.get('page', 1)
    page_obj = paginator.get_page(page_number)

    context = {
        'herramientas_page': page_obj,
        'q': q,
        'filtro_disp': filtro_disp,
        'kpi_total_tipos': total_herramientas,
        'kpi_total_unidades': total_unidades_disponibles,
        'kpi_con_stock': total_con_stock,
        'kpi_sin_stock': total_sin_stock,
    }
    return render(request, 'herramientas/panel_herramientas.html', context)


@login_required(login_url='main:login')
@permiso_modulo_requerido('acceso_herramientas')
@require_POST
def agregar_herramienta_ajax(request):
    """
    Agrega una nueva herramienta de medición al catálogo (`tbl_herramientas`)
    con su cantidad disponible en el área de Inspección Recibos.
    """
    asegurar_esquema_herramientas()

    try:
        data = json.loads(request.body.decode('utf-8'))
    except (ValueError, UnicodeDecodeError):
        data = request.POST

    descripcion = str(data.get('descripcion', '')).strip().upper()
    cantidad_raw = data.get('cantidad_disponible', 1)

    if not descripcion:
        return JsonResponse({
            'status': 'error',
            'message': 'El nombre o descripción de la herramienta es obligatorio.'
        }, status=400)

    try:
        cantidad = max(0, int(cantidad_raw))
    except (ValueError, TypeError):
        cantidad = 1

    # Verificar si ya existe una herramienta con el mismo nombre
    existente = herramientas.objects.filter(descripcion__iexact=descripcion).first()
    if existente:
        return JsonResponse({
            'status': 'error',
            'message': f'La herramienta "{descripcion}" ya se encuentra registrada (ID #{existente.id_herramienta}). Puede actualizar su cantidad directamente en la tabla.'
        }, status=400)

    try:
        nueva = herramientas.objects.create(
            descripcion=descripcion[:150],
            cantidad_disponible=cantidad
        )

        if request.user.is_authenticated:
            try:
                ct = ContentType.objects.get_for_model(herramientas)
                LogEntry.objects.log_action(
                    user_id=request.user.id,
                    content_type_id=ct.pk,
                    object_id=str(nueva.pk),
                    object_repr=f"Herramienta {nueva.descripcion}",
                    action_flag=ADDITION,
                    change_message=f"Herramienta registrada en Inspección Recibos con {cantidad} unidad(es) disponible(s)."
                )
            except Exception:
                pass

        return JsonResponse({
            'status': 'success',
            'message': f'Herramienta "{nueva.descripcion}" agregada con {nueva.cantidad_disponible} unidad(es) disponible(s).',
            'herramienta': {
                'id_herramienta': nueva.id_herramienta,
                'descripcion': nueva.descripcion,
                'cantidad_disponible': nueva.cantidad_disponible,
            }
        })
    except Exception as e:
        return JsonResponse({
            'status': 'error',
            'message': f'Error al registrar herramienta: {str(e)}'
        }, status=500)


@login_required(login_url='main:login')
@permiso_modulo_requerido('acceso_herramientas')
@require_POST
def actualizar_herramienta_ajax(request):
    """
    Actualiza (personaliza) el nombre/descripción y/o la cantidad disponible
    en el área de Inspección Recibos de una herramienta existente.
    """
    asegurar_esquema_herramientas()

    try:
        data = json.loads(request.body.decode('utf-8'))
    except (ValueError, UnicodeDecodeError):
        data = request.POST

    id_herramienta = data.get('id_herramienta')
    descripcion_nueva = data.get('descripcion')
    cantidad_raw = data.get('cantidad_disponible')

    if not id_herramienta:
        return JsonResponse({
            'status': 'error',
            'message': 'El identificador de la herramienta es requerido.'
        }, status=400)

    try:
        item = herramientas.objects.get(pk=int(id_herramienta))
    except (ValueError, TypeError, herramientas.DoesNotExist):
        return JsonResponse({
            'status': 'error',
            'message': f'No se encontró la herramienta con ID #{id_herramienta}.'
        }, status=404)

    desc_anterior = item.descripcion
    cant_anterior = item.cantidad_disponible if item.cantidad_disponible is not None else 0

    if descripcion_nueva is not None:
        desc_limpia = str(descripcion_nueva).strip().upper()
        if not desc_limpia:
            return JsonResponse({
                'status': 'error',
                'message': 'La descripción de la herramienta no puede quedar vacía.'
            }, status=400)
        duplicado = herramientas.objects.filter(descripcion__iexact=desc_limpia).exclude(pk=item.pk).first()
        if duplicado:
            return JsonResponse({
                'status': 'error',
                'message': f'Ya existe otra herramienta con el nombre "{desc_limpia}".'
            }, status=400)
        item.descripcion = desc_limpia[:150]

    if cantidad_raw is not None:
        try:
            item.cantidad_disponible = max(0, int(cantidad_raw))
        except (ValueError, TypeError):
            return JsonResponse({
                'status': 'error',
                'message': 'La cantidad disponible debe ser un número entero mayor o igual a 0.'
            }, status=400)

    try:
        item.save()

        if request.user.is_authenticated:
            try:
                ct = ContentType.objects.get_for_model(herramientas)
                LogEntry.objects.log_action(
                    user_id=request.user.id,
                    content_type_id=ct.pk,
                    object_id=str(item.pk),
                    object_repr=f"Herramienta {item.descripcion}",
                    action_flag=CHANGE,
                    change_message=(
                        f"Actualizada herramienta #{item.pk}: "
                        f"'{desc_anterior}' ({cant_anterior} uds) -> '{item.descripcion}' ({item.cantidad_disponible} uds)."
                    )
                )
            except Exception:
                pass

        # Recalcular KPIs globales para actualizar la UI en tiempo real
        qs_base = herramientas.objects.exclude(descripcion__isnull=True).exclude(descripcion='')
        total_tipos = qs_base.count()
        total_unidades = qs_base.aggregate(s=Sum('cantidad_disponible')).get('s') or 0
        con_stock = qs_base.filter(cantidad_disponible__gt=0).count()
        sin_stock = qs_base.filter(cantidad_disponible__lte=0).count()

        return JsonResponse({
            'status': 'success',
            'message': f'Herramienta "{item.descripcion}" actualizada ({item.cantidad_disponible} disponible(s) en Inspección Recibos).',
            'herramienta': {
                'id_herramienta': item.id_herramienta,
                'descripcion': item.descripcion,
                'cantidad_disponible': item.cantidad_disponible,
            },
            'kpis': {
                'total_tipos': total_tipos,
                'total_unidades': total_unidades,
                'con_stock': con_stock,
                'sin_stock': sin_stock,
            }
        })
    except Exception as e:
        return JsonResponse({
            'status': 'error',
            'message': f'Error al actualizar la herramienta: {str(e)}'
        }, status=500)


@login_required(login_url='main:login')
@permiso_modulo_requerido('acceso_herramientas')
@require_POST
def eliminar_herramienta_ajax(request):
    """
    Elimina una herramienta del catálogo `tbl_herramientas`.
    """
    try:
        data = json.loads(request.body.decode('utf-8'))
    except (ValueError, UnicodeDecodeError):
        data = request.POST

    id_herramienta = data.get('id_herramienta')
    if not id_herramienta:
        return JsonResponse({
            'status': 'error',
            'message': 'El identificador de la herramienta es requerido.'
        }, status=400)

    try:
        item = herramientas.objects.get(pk=int(id_herramienta))
        nombre = item.descripcion
        pk_str = str(item.pk)
        item.delete()

        if request.user.is_authenticated:
            try:
                ct = ContentType.objects.get_for_model(herramientas)
                LogEntry.objects.log_action(
                    user_id=request.user.id,
                    content_type_id=ct.pk,
                    object_id=pk_str,
                    object_repr=f"Herramienta {nombre}",
                    action_flag=DELETION,
                    change_message=f"Herramienta '{nombre}' (#{pk_str}) eliminada del catálogo de Inspección Recibos."
                )
            except Exception:
                pass

        return JsonResponse({
            'status': 'success',
            'message': f'Herramienta "{nombre}" eliminada correctamente.'
        })
    except herramientas.DoesNotExist:
        return JsonResponse({
            'status': 'error',
            'message': 'La herramienta ya no existe en la base de datos.'
        }, status=404)
    except Exception as e:
        return JsonResponse({
            'status': 'error',
            'message': f'Error al eliminar herramienta: {str(e)}'
        }, status=500)

