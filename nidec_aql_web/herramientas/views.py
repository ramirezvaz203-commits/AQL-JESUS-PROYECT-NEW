"""
=============================================================================
VISTAS: CATÁLOGO Y DISPONIBILIDAD DE HERRAMIENTAS - NIDEC AQL
Módulo para visualizar herramientas e instrumentos de medición disponibles
en el área de Inspección Recibos, basado en `class herramientas(models.Model)`.
Permite visualizar y editar en línea todos los campos de calibración y
disponibilidad (`gage_nid`, `descripcion`, `estado_cal`, `ultima_cal`,
`proxima_cal`, `tipo_cal`, `condicion`, `cantidad_disponible`).
=============================================================================
"""

from datetime import date, datetime
import json
from django.shortcuts import render
from django.http import JsonResponse
from django.views.decorators.http import require_POST
from django.views.decorators.csrf import ensure_csrf_cookie
from django.contrib.auth.decorators import login_required
from django.core.paginator import Paginator
from django.db import transaction
from django.db.models import Q, Sum
from django.contrib.admin.models import LogEntry, ADDITION, CHANGE, DELETION
from django.contrib.contenttypes.models import ContentType

from main.decorators import permiso_modulo_requerido
from .models import herramientas, asegurar_esquema_herramientas


def _registrar_log_herramienta(request, object_id, object_repr, action_flag, change_message):
    """Registra una entrada de auditoría en `django_admin_log` dentro de un savepoint aislado."""
    if not request.user.is_authenticated:
        return
    try:
        with transaction.atomic():
            ct = ContentType.objects.get_for_model(herramientas)
            LogEntry.objects.create(
                user_id=request.user.id,
                content_type_id=ct.pk,
                object_id=str(object_id),
                object_repr=str(object_repr)[:200],
                action_flag=action_flag,
                change_message=change_message,
            )
    except Exception:
        pass


def _texto_opcional(raw, max_len):
    """Normaliza un texto opcional recortando espacios o devolviendo None si está vacío."""
    val = str(raw if raw is not None else '').strip()
    return val[:max_len] if val else None


def _parse_fecha_iso(raw):
    """Convierte una cadena ISO (`YYYY-MM-DD`) o `DD/MM/YYYY` a `date`, o None si está vacía."""
    if raw in (None, ''):
        return None
    if isinstance(raw, date):
        return raw
    texto = str(raw).strip()
    for fmt in ('%Y-%m-%d', '%d/%m/%Y'):
        try:
            return datetime.strptime(texto, fmt).date()
        except ValueError:
            continue
    raise ValueError(f'Formato de fecha inválido: "{texto}". Use YYYY-MM-DD.')


def _serializar_herramienta(item):
    """Serializa una instancia de `herramientas` a diccionario JSON."""
    return {
        'id_herramienta': item.id_herramienta,
        'gage_nid': item.gage_nid or '',
        'descripcion': item.descripcion or '',
        'estado_cal': item.estado_cal or '',
        'ultima_cal': item.ultima_cal.isoformat() if item.ultima_cal else '',
        'proxima_cal': item.proxima_cal.isoformat() if item.proxima_cal else '',
        'tipo_cal': item.tipo_cal or '',
        'condicion': item.condicion or '',
        'cantidad_disponible': item.cantidad_disponible if item.cantidad_disponible is not None else 0,
    }


def _calcular_kpis():
    """Calcula los indicadores KPI globales sobre todos los registros de `tbl_herramientas`."""
    qs_base = herramientas.objects.all()
    total_tipos = qs_base.count()
    total_unidades = qs_base.aggregate(total_unidades=Sum('cantidad_disponible')).get('total_unidades') or 0
    con_stock = qs_base.filter(cantidad_disponible__gt=0).count()
    sin_stock = qs_base.filter(cantidad_disponible__lte=0).count()
    return {
        'total_tipos': total_tipos,
        'total_unidades': total_unidades,
        'con_stock': con_stock,
        'sin_stock': sin_stock,
    }


def _leer_payload_json(request):
    """Extrae el cuerpo JSON de la petición o cae en `request.POST`."""
    try:
        return json.loads(request.body.decode('utf-8'))
    except (ValueError, UnicodeDecodeError):
        return request.POST


def _obtener_opciones_columna(campo):
    """Obtiene valores distintos no vacíos de una columna de texto para filtros."""
    valores = (
        herramientas.objects
        .exclude(**{f'{campo}__isnull': True})
        .exclude(**{campo: ''})
        .values_list(campo, flat=True)
        .distinct()
        .order_by(campo)
    )
    return list(valores)


def _aplicar_filtro_select_columna(qs, campo, valor):
    """Filtra por coincidencia exacta case-insensitive o por registros vacíos/nulos."""
    if not valor:
        return qs
    if valor == '__VACIO__':
        return qs.filter(Q(**{f'{campo}__isnull': True}) | Q(**{campo: ''}))
    return qs.filter(**{f'{campo}__iexact': valor})


@login_required(login_url='main:login')
@permiso_modulo_requerido('acceso_herramientas')
@ensure_csrf_cookie
def panel_herramientas_view(request):
    """
    Renderiza el panel principal de Herramientas Disponibles en el área de
    Inspección Recibos con todos los registros existentes, campos editables
    en línea, filtros por columna, paginación e indicadores KPI.
    """
    asegurar_esquema_herramientas()

    q = request.GET.get('q', '').strip()
    f_gage_nid = request.GET.get('f_gage_nid', '').strip()
    f_descripcion = request.GET.get('f_descripcion', '').strip()
    f_estado_cal = request.GET.get('f_estado_cal', '').strip()
    f_ultima_cal = request.GET.get('f_ultima_cal', '').strip()
    f_proxima_cal = request.GET.get('f_proxima_cal', '').strip()
    f_tipo_cal = request.GET.get('f_tipo_cal', '').strip()
    f_condicion = request.GET.get('f_condicion', '').strip()
    per_page_param = request.GET.get('per_page', '25').strip().upper()

    kpis = _calcular_kpis()

    qs = herramientas.objects.all().order_by('id_herramienta')
    if q:
        qs = qs.filter(
            Q(gage_nid__icontains=q)
            | Q(descripcion__icontains=q)
            | Q(estado_cal__icontains=q)
            | Q(tipo_cal__icontains=q)
            | Q(condicion__icontains=q)
        )

    if f_gage_nid:
        if f_gage_nid == '__VACIO__':
            qs = qs.filter(Q(gage_nid__isnull=True) | Q(gage_nid=''))
        else:
            qs = qs.filter(gage_nid__icontains=f_gage_nid)

    if f_descripcion:
        qs = qs.filter(descripcion__icontains=f_descripcion)

    qs = _aplicar_filtro_select_columna(qs, 'estado_cal', f_estado_cal)
    qs = _aplicar_filtro_select_columna(qs, 'tipo_cal', f_tipo_cal)
    qs = _aplicar_filtro_select_columna(qs, 'condicion', f_condicion)

    for campo_fecha, raw_fecha in (('ultima_cal', f_ultima_cal), ('proxima_cal', f_proxima_cal)):
        if raw_fecha:
            try:
                fecha_obj = _parse_fecha_iso(raw_fecha)
                if fecha_obj is not None:
                    qs = qs.filter(**{campo_fecha: fecha_obj})
            except ValueError:
                pass

    if per_page_param in ('25', '50', '100'):
        per_page = int(per_page_param)
    elif per_page_param == 'TODOS':
        per_page = max(1, qs.count())
    else:
        per_page_param = '25'
        per_page = 25

    paginator = Paginator(qs, per_page)
    page_number = request.GET.get('page', 1)
    page_obj = paginator.get_page(page_number)
    rango_paginas = list(paginator.get_elided_page_range(page_obj.number, on_each_side=2, on_ends=1))

    params_sin_page = request.GET.copy()
    params_sin_page.pop('page', None)
    querystring_filtros = params_sin_page.urlencode()

    hay_filtros_activos = any([
        q, f_gage_nid, f_descripcion, f_estado_cal,
        f_ultima_cal, f_proxima_cal, f_tipo_cal, f_condicion,
    ])

    context = {
        'herramientas_page': page_obj,
        'rango_paginas': rango_paginas,
        'ellipsis': Paginator.ELLIPSIS,
        'querystring_filtros': querystring_filtros,
        'q': q,
        'f_gage_nid': f_gage_nid,
        'f_descripcion': f_descripcion,
        'f_estado_cal': f_estado_cal,
        'f_ultima_cal': f_ultima_cal,
        'f_proxima_cal': f_proxima_cal,
        'f_tipo_cal': f_tipo_cal,
        'f_condicion': f_condicion,
        'per_page': per_page_param,
        'hay_filtros_activos': hay_filtros_activos,
        'opciones_estado_cal': _obtener_opciones_columna('estado_cal'),
        'opciones_tipo_cal': _obtener_opciones_columna('tipo_cal'),
        'opciones_condicion': _obtener_opciones_columna('condicion'),
        'kpi_total_tipos': kpis['total_tipos'],
        'kpi_total_unidades': kpis['total_unidades'],
        'kpi_con_stock': kpis['con_stock'],
        'kpi_sin_stock': kpis['sin_stock'],
    }
    return render(request, 'herramientas/panel_herramientas.html', context)


@login_required(login_url='main:login')
@permiso_modulo_requerido('acceso_herramientas')
@require_POST
def agregar_herramienta_ajax(request):
    """
    Agrega una nueva herramienta de medición al catálogo (`tbl_herramientas`)
    con su Gage NID, datos de calibración y cantidad disponible.
    """
    asegurar_esquema_herramientas()

    data = _leer_payload_json(request)

    gage_nid = _texto_opcional(data.get('gage_nid'), 100)
    descripcion = str(data.get('descripcion', '')).strip().upper()
    estado_cal = _texto_opcional(data.get('estado_cal'), 50)
    tipo_cal = _texto_opcional(data.get('tipo_cal'), 50)
    condicion = _texto_opcional(data.get('condicion'), 50)
    cantidad_raw = data.get('cantidad_disponible', 1)

    if not descripcion:
        return JsonResponse({
            'status': 'error',
            'message': 'El nombre o descripción de la herramienta es obligatorio.'
        }, status=400)

    try:
        ultima_cal = _parse_fecha_iso(data.get('ultima_cal'))
        proxima_cal = _parse_fecha_iso(data.get('proxima_cal'))
    except ValueError as err:
        return JsonResponse({'status': 'error', 'message': str(err)}, status=400)

    try:
        cantidad = max(0, int(cantidad_raw))
    except (ValueError, TypeError):
        cantidad = 1

    if gage_nid and herramientas.objects.filter(gage_nid__iexact=gage_nid).exists():
        return JsonResponse({
            'status': 'error',
            'message': f'Ya existe una herramienta registrada con el Gage NID "{gage_nid}".'
        }, status=400)

    try:
        nueva = herramientas.objects.create(
            gage_nid=gage_nid,
            descripcion=descripcion[:150],
            estado_cal=estado_cal,
            ultima_cal=ultima_cal,
            proxima_cal=proxima_cal,
            tipo_cal=tipo_cal,
            condicion=condicion,
            cantidad_disponible=cantidad,
        )

        _registrar_log_herramienta(
            request,
            nueva.pk,
            f"Herramienta {nueva.gage_nid or nueva.descripcion}",
            ADDITION,
            f"Herramienta registrada ({nueva.gage_nid or 'sin Gage NID'} - {nueva.descripcion}) con {cantidad} unidad(es).",
        )

        return JsonResponse({
            'status': 'success',
            'message': f'Herramienta "{nueva.descripcion}" agregada correctamente.',
            'herramienta': _serializar_herramienta(nueva),
            'kpis': _calcular_kpis(),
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
    Actualiza cualquiera de los campos editables de una herramienta existente
    en `tbl_herramientas` (descripción, estado/fechas/tipo/condición de
    calibración, Gage NID desde el modal o cantidad disponible).
    """
    asegurar_esquema_herramientas()

    data = _leer_payload_json(request)
    id_herramienta = data.get('id_herramienta')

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

    if 'gage_nid' in data:
        gage_nuevo = _texto_opcional(data.get('gage_nid'), 100)
        if gage_nuevo and herramientas.objects.filter(gage_nid__iexact=gage_nuevo).exclude(pk=item.pk).exists():
            return JsonResponse({
                'status': 'error',
                'message': f'Ya existe otra herramienta con el Gage NID "{gage_nuevo}".'
            }, status=400)
        item.gage_nid = gage_nuevo

    if 'descripcion' in data and data.get('descripcion') is not None:
        desc_limpia = str(data.get('descripcion')).strip().upper()
        if not desc_limpia:
            return JsonResponse({
                'status': 'error',
                'message': 'La descripción de la herramienta no puede quedar vacía.'
            }, status=400)
        item.descripcion = desc_limpia[:150]

    for campo, max_len in (('estado_cal', 50), ('tipo_cal', 50), ('condicion', 50)):
        if campo in data:
            setattr(item, campo, _texto_opcional(data.get(campo), max_len))

    for campo_fecha in ('ultima_cal', 'proxima_cal'):
        if campo_fecha in data:
            try:
                setattr(item, campo_fecha, _parse_fecha_iso(data.get(campo_fecha)))
            except ValueError as err:
                return JsonResponse({'status': 'error', 'message': str(err)}, status=400)

    if 'cantidad_disponible' in data and data.get('cantidad_disponible') is not None:
        try:
            item.cantidad_disponible = max(0, int(data.get('cantidad_disponible')))
        except (ValueError, TypeError):
            return JsonResponse({
                'status': 'error',
                'message': 'La cantidad disponible debe ser un número entero mayor o igual a 0.'
            }, status=400)

    try:
        item.save()

        _registrar_log_herramienta(
            request,
            item.pk,
            f"Herramienta {item.gage_nid or item.descripcion}",
            CHANGE,
            (
                f"Actualizada herramienta #{item.pk} ({item.gage_nid or 'sin Gage NID'}): "
                f"'{desc_anterior}' ({cant_anterior} uds) -> '{item.descripcion}' ({item.cantidad_disponible} uds)."
            ),
        )

        return JsonResponse({
            'status': 'success',
            'message': f'Herramienta "{item.gage_nid or item.descripcion}" actualizada correctamente.',
            'herramienta': _serializar_herramienta(item),
            'kpis': _calcular_kpis(),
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
    data = _leer_payload_json(request)
    id_herramienta = data.get('id_herramienta')
    if not id_herramienta:
        return JsonResponse({
            'status': 'error',
            'message': 'El identificador de la herramienta es requerido.'
        }, status=400)

    try:
        item = herramientas.objects.get(pk=int(id_herramienta))
        nombre = item.gage_nid or item.descripcion
        pk_str = str(item.pk)
        item.delete()

        _registrar_log_herramienta(
            request,
            pk_str,
            f"Herramienta {nombre}",
            DELETION,
            f"Herramienta '{nombre}' (#{pk_str}) eliminada del catálogo de Inspección Recibos.",
        )

        return JsonResponse({
            'status': 'success',
            'message': f'Herramienta "{nombre}" eliminada correctamente.',
            'kpis': _calcular_kpis(),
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
