"""
=============================================================================
VISTAS: HISTORIAL Y REGISTRO DE INSPECCIONES - NIDEC AQL
Consulta histórica de lotes inspeccionados, modificación de dictámenes
(Aceptado / Rechazado / Desviaciones) en tblrec_registros y exportación a Excel.
=============================================================================
"""

import json
import re
from datetime import datetime

from django.shortcuts import render
from django.http import JsonResponse, HttpResponse
from django.views.decorators.http import require_POST, require_GET
from django.core.paginator import Paginator, EmptyPage, PageNotAnInteger
from django.core.cache import cache
from django.db.models import Q, Count
from django.contrib.auth.decorators import login_required
from django.contrib.admin.models import LogEntry, CHANGE
from django.contrib.contenttypes.models import ContentType

import openpyxl
from openpyxl.styles import Font, PatternFill, Alignment, Border, Side
from openpyxl.utils import get_column_letter

from main.decorators import permiso_modulo_requerido, es_gerente_o_supervisor, requiere_gerente_o_supervisor
from reportes.models import RegistroInspeccion, DetalleInspeccion
from recepcion.models import HistRecibos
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


def enriquecer_registros_con_histrecibos(registros_lista):
    """
    Enriquece una lista o slice de RegistroInspeccion con los datos de
    Packing Slip y Bill of Lading provenientes de HistRecibos (tblrec_histrecibos)
    en una sola consulta SQL agrupada en memoria (O(1) queries).
    """
    if not registros_lista:
        return registros_lista

    partes = {
        r.num_parte.strip().upper()
        for r in registros_lista
        if getattr(r, 'num_parte', None) and str(r.num_parte).strip()
    }
    if not partes:
        for r in registros_lista:
            r.packing_slip = ''
            r.bill_of_lading = ''
        return registros_lista

    hists = list(
        HistRecibos.objects.filter(item__in=partes)
        .order_by('-id_material')
    )

    # Indexar por (item, supplier) y por item
    hist_por_clave = {}
    hist_por_item = {}
    for h in hists:
        it = (h.item or '').strip().upper()
        supp = (h.supplier or '').strip().upper()
        if it:
            if (it, supp) not in hist_por_clave:
                hist_por_clave[(it, supp)] = h
            if it not in hist_por_item:
                hist_por_item[it] = h

    for r in registros_lista:
        it = (r.num_parte or '').strip().upper()
        supp = (r.proveedor or '').strip().upper()
        match = hist_por_clave.get((it, supp)) or hist_por_item.get(it)
        if match:
            r.packing_slip = str(match.packing_slip or '').strip()
            r.bill_of_lading = str(match.bill_of_lading or '').strip()
        else:
            r.packing_slip = ''
            r.bill_of_lading = ''

    return registros_lista


def aplicar_filtros_registros(queryset, params):
    """
    Aplica los filtros de búsqueda a la queryset de RegistroInspeccion
    según los parámetros enviados (GET).
    """
    f_lote = params.get('lote', '').strip()
    f_parte = params.get('num_parte', '').strip()
    f_proveedor = params.get('proveedor', '').strip()
    f_inspector = params.get('inspector', '').strip()
    f_estado = params.get('estado', '').strip()
    f_desviacion = params.get('desviacion', '').strip()
    f_fecha_desde = params.get('fecha_desde', '').strip()
    f_fecha_hasta = params.get('fecha_hasta', '').strip()
    f_packing_slip = params.get('packing_slip', '').strip()
    f_bill_of_lading = params.get('bill_of_lading', '').strip()

    if f_lote:
        queryset = queryset.filter(lote__icontains=f_lote)

    if f_parte:
        queryset = queryset.filter(num_parte=f_parte)

    if f_proveedor:
        queryset = queryset.filter(proveedor=f_proveedor)

    if f_inspector:
        queryset = queryset.filter(inspector=f_inspector)

    if f_packing_slip or f_bill_of_lading:
        hist_filtros = {}
        if f_packing_slip:
            hist_filtros['packing_slip__icontains'] = f_packing_slip
        if f_bill_of_lading:
            hist_filtros['bill_of_lading__icontains'] = f_bill_of_lading
        partes_coincidentes = list(
            HistRecibos.objects.filter(**hist_filtros)
            .values_list('item', flat=True)
            .distinct()
        )
        queryset = queryset.filter(num_parte__in=partes_coincidentes)

    if f_estado:
        if f_estado.upper() == 'ACEPTADO':
            queryset = queryset.filter(Q(estado__iexact='ACEPTADO') | Q(estado__iexact='APROBADO'))
        elif f_estado.upper() == 'RECHAZADO':
            queryset = queryset.filter(estado__iexact='RECHAZADO')
        else:
            queryset = queryset.filter(estado__iexact=f_estado)

    if f_desviacion:
        if f_desviacion == 'con':
            queryset = queryset.filter(num_desviacion__isnull=False).exclude(num_desviacion=0)
        elif f_desviacion == 'sin':
            queryset = queryset.filter(Q(num_desviacion__isnull=True) | Q(num_desviacion=0))

    if f_fecha_desde:
        try:
            d_desde = datetime.strptime(f_fecha_desde, '%Y-%m-%d').date()
            queryset = queryset.filter(fecha__gte=d_desde)
        except (ValueError, TypeError):
            pass

    if f_fecha_hasta:
        try:
            d_hasta = datetime.strptime(f_fecha_hasta, '%Y-%m-%d').date()
            queryset = queryset.filter(fecha__lte=d_hasta)
        except (ValueError, TypeError):
            pass

    return queryset


@login_required(login_url='main:login')
@permiso_modulo_requerido('acceso_reportes')
def listado_registros_view(request):
    """
    Renderiza la tabla de historial y trazabilidad de lotes inspeccionados.
    Permite filtrar por desplegables basados en datos reales de la BD:
    - Número de parte
    - Proveedor
    - Inspector / Auditor
    - Estado de Dictamen
    - Presencia de Desviación
    - Rango de fechas (desde / hasta)
    - Lote (búsqueda de texto)
    Incluye métricas rápidas (KPIs), paginación dinámica y modal para modificar dictamen.
    """
    base_qs = RegistroInspeccion.objects.all().order_by('-id_registro')

    # Métricas globales del sistema consolidadas en una sola consulta SQL
    metricas_globales = RegistroInspeccion.objects.aggregate(
        total=Count('id_registro'),
        aceptados=Count('id_registro', filter=Q(estado__iexact='ACEPTADO') | Q(estado__iexact='APROBADO')),
        rechazados=Count('id_registro', filter=Q(estado__iexact='RECHAZADO')),
        desviaciones=Count('id_registro', filter=Q(num_desviacion__isnull=False) & ~Q(num_desviacion=0)),
    )
    total_registros_global = metricas_globales['total'] or 0
    total_aceptados_global = metricas_globales['aceptados'] or 0
    total_rechazados_global = metricas_globales['rechazados'] or 0
    total_desviaciones_global = metricas_globales['desviaciones'] or 0

    # Listas distintas para poblar los filtros desplegables (con caché de 60s y tope seguro de 1000)
    filtros_cache = cache.get('reportes_filtros_desplegables')
    if filtros_cache is not None:
        lista_partes, lista_proveedores, lista_inspectores = filtros_cache
    else:
        lista_partes = list(
            RegistroInspeccion.objects
            .exclude(num_parte__isnull=True)
            .exclude(num_parte='')
            .values_list('num_parte', flat=True)
            .distinct()
            .order_by('num_parte')[:1000]
        )

        lista_proveedores = list(
            RegistroInspeccion.objects
            .exclude(proveedor__isnull=True)
            .exclude(proveedor='')
            .values_list('proveedor', flat=True)
            .distinct()
            .order_by('proveedor')[:1000]
        )

        lista_inspectores = list(
            RegistroInspeccion.objects
            .exclude(inspector__isnull=True)
            .exclude(inspector='')
            .values_list('inspector', flat=True)
            .distinct()
            .order_by('inspector')[:500]
        )
        cache.set('reportes_filtros_desplegables', (lista_partes, lista_proveedores, lista_inspectores), 60)

    # Capturar parámetros de filtro
    f_lote = request.GET.get('lote', '').strip()
    f_parte = request.GET.get('num_parte', '').strip()
    f_proveedor = request.GET.get('proveedor', '').strip()
    f_inspector = request.GET.get('inspector', '').strip()
    f_estado = request.GET.get('estado', '').strip()
    f_desviacion = request.GET.get('desviacion', '').strip()
    f_fecha_desde = request.GET.get('fecha_desde', '').strip()
    f_fecha_hasta = request.GET.get('fecha_hasta', '').strip()
    f_packing_slip = request.GET.get('packing_slip', '').strip()
    f_bill_of_lading = request.GET.get('bill_of_lading', '').strip()

    # Tamaño de página seleccionable (10, 25, 50, 100)
    per_page_str = request.GET.get('per_page', '25').strip()
    try:
        per_page = int(per_page_str)
        if per_page not in [10, 25, 50, 100]:
            per_page = 25
    except (ValueError, TypeError):
        per_page = 25

    # Aplicar filtros y paginación directa en SQL (LIMIT / OFFSET)
    registros_filtrados = aplicar_filtros_registros(base_qs, request.GET)
    paginator = Paginator(registros_filtrados, per_page)
    total_filtrados = paginator.count
    page_number = request.GET.get('page', 1)
    try:
        registros_paginados = paginator.page(page_number)
    except PageNotAnInteger:
        registros_paginados = paginator.page(1)
    except EmptyPage:
        registros_paginados = paginator.page(paginator.num_pages)

    # Enriquecer únicamente los registros visibles de la página actual con datos de HistRecibos
    enriquecer_registros_con_histrecibos(registros_paginados.object_list)

    # Rango de páginas con elipses amigables (ej: 1, 2, ..., 5, 6, 7, ..., 20)
    try:
        page_range = paginator.get_elided_page_range(
            number=registros_paginados.number,
            on_each_side=2,
            on_ends=1
        )
    except Exception:
        page_range = paginator.page_range

    # Construir querystring sin 'page' para conservar filtros en links de paginación
    params_copia = request.GET.copy()
    if 'page' in params_copia:
        params_copia.pop('page')
    querystring_sin_page = params_copia.urlencode()

    # Querystring completo para enlace de exportación Excel
    querystring_export = params_copia.urlencode()

    usuario_actual = obtener_usuario_actual(request)
    puede_modificar = es_gerente_o_supervisor(request)

    hay_filtros_activos = bool(
        f_lote or f_parte or f_proveedor or f_inspector or f_estado or
        f_desviacion or f_fecha_desde or f_fecha_hasta or
        f_packing_slip or f_bill_of_lading
    )

    context = {
        'registros': registros_paginados,
        'page_range': page_range,
        'per_page': per_page,
        'total_registros': total_registros_global,
        'total_filtrados': total_filtrados,
        'total_aceptados': total_aceptados_global,
        'total_rechazados': total_rechazados_global,
        'total_desviaciones': total_desviaciones_global,
        'lista_partes': lista_partes,
        'lista_proveedores': lista_proveedores,
        'lista_inspectores': lista_inspectores,
        'f_lote': f_lote,
        'f_parte': f_parte,
        'f_proveedor': f_proveedor,
        'f_inspector': f_inspector,
        'f_estado': f_estado,
        'f_desviacion': f_desviacion,
        'f_fecha_desde': f_fecha_desde,
        'f_fecha_hasta': f_fecha_hasta,
        'f_packing_slip': f_packing_slip,
        'f_bill_of_lading': f_bill_of_lading,
        'hay_filtros_activos': hay_filtros_activos,
        'querystring_sin_page': querystring_sin_page,
        'querystring_export': querystring_export,
        'usuario_actual': usuario_actual,
        'puede_modificar': puede_modificar,
    }

    return render(request, 'reportes/listado_registros.html', context)


@login_required(login_url='main:login')
@permiso_modulo_requerido('acceso_reportes')
def exportar_excel_view(request):
    """
    Genera un archivo Excel (.xlsx) corporativo con la información
    filtrada actualmente en el historial de inspecciones.
    Aplica estilos corporativos Nidec (colores de marca, encabezados en negrita,
    alineación adecuada y formato automático de ancho de columnas).
    """
    base_qs = RegistroInspeccion.objects.all().order_by('-id_registro')
    registros = aplicar_filtros_registros(base_qs, request.GET)

    # Crear libro de trabajo
    wb = openpyxl.Workbook()
    ws = wb.active
    ws.title = "Historial Inspecciones"
    ws.views.sheetView[0].showGridLines = True

    # Paleta de colores corporativos Nidec
    color_verde_nidec = "009B4A"
    color_verde_suave = "DCFCE7"
    color_rojo_suave = "FEE2E2"
    color_gris_borde = "CBD5E1"

    # Fuentes y estilos
    font_titulo = Font(name="Calibri", size=14, bold=True, color="009B4A")
    font_subtitulo = Font(name="Calibri", size=10, italic=True, color="475569")
    font_header = Font(name="Calibri", size=11, bold=True, color="FFFFFF")
    font_data = Font(name="Calibri", size=10, color="0F172A")
    font_aceptado = Font(name="Calibri", size=10, bold=True, color="166534")
    font_rechazado = Font(name="Calibri", size=10, bold=True, color="991B1B")

    fill_header = PatternFill(start_color=color_verde_nidec, end_color=color_verde_nidec, fill_type="solid")
    fill_aceptado = PatternFill(start_color=color_verde_suave, end_color=color_verde_suave, fill_type="solid")
    fill_rechazado = PatternFill(start_color=color_rojo_suave, end_color=color_rojo_suave, fill_type="solid")
    fill_zebra = PatternFill(start_color="F8FAFC", end_color="F8FAFC", fill_type="solid")

    borde_fino = Border(
        left=Side(style='thin', color=color_gris_borde),
        right=Side(style='thin', color=color_gris_borde),
        top=Side(style='thin', color=color_gris_borde),
        bottom=Side(style='thin', color=color_gris_borde)
    )

    align_center = Alignment(horizontal="center", vertical="center")
    align_left = Alignment(horizontal="left", vertical="center")
    align_right = Alignment(horizontal="right", vertical="center")

    # 1. Título corporativo
    ws.merge_cells("A1:X1")
    ws["A1"] = "NIDEC MOTORES REYNOSA &bull; SISTEMA DE CONTROL DE CALIDAD AQL"
    ws["A1"].font = font_titulo
    ws["A1"].alignment = align_left

    ws.merge_cells("A2:X2")
    fecha_reporte = datetime.now().strftime("%d/%m/%Y %H:%M")
    usuario_rep = obtener_usuario_actual(request)
    ws["A2"] = f"Reporte de Historial y Trazabilidad de Inspecciones | Generado el {fecha_reporte} por {usuario_rep} | Total registros: {registros.count()}"
    ws["A2"].font = font_subtitulo
    ws["A2"].alignment = align_left

    # 2. Encabezados de columnas
    encabezados = [
        "ID",
        "FECHA REGISTRO",
        "HORA",
        "LOTE",
        "NÚMERO DE PARTE",
        "PROVEEDOR",
        "PACKING SLIP",
        "BILL OF LADING",
        "COMPONENTE",
        "AUDITOR / INSPECTOR",
        "ESTADO",
        "DESVIACIÓN",
        "NÚM. OR",
        "NÚM. SCAR",
        "CANTIDAD LOTE",
        "TIPO LOTE",
        "MUESTRA MEDIBLE",
        "MUESTRA VISUAL",
        "AQL MEDIBLE",
        "AQL VISUAL",
        "PPMS MEDIBLES",
        "PPMS TOTALES",
        "FECHA MANUFACTURA",
        "TRAZABILIDAD / NOTAS"
    ]

    fila_header = 4
    ws.row_dimensions[fila_header].height = 26

    for col_idx, col_name in enumerate(encabezados, start=1):
        cell = ws.cell(row=fila_header, column=col_idx, value=col_name)
        cell.font = font_header
        cell.fill = fill_header
        cell.alignment = align_center
        cell.border = borde_fino

    # 3. Llenado de filas de datos con enriquecimiento en lote (O(1) queries)
    fila_actual = 5
    registros_export = list(registros[:10000])
    enriquecer_registros_con_histrecibos(registros_export)

    for r in registros_export:
        ws.row_dimensions[fila_actual].height = 20

        # Formatear fechas y horas
        f_reg_str = r.fecha.strftime("%d/%m/%Y") if hasattr(r.fecha, 'strftime') else str(r.fecha or '')
        h_ins_str = r.hora_inspeccion.strftime("%H:%M") if hasattr(r.hora_inspeccion, 'strftime') else str(r.hora_inspeccion or '')
        f_man_str = r.fecha_manufactura.strftime("%d/%m/%Y %H:%M") if hasattr(r.fecha_manufactura, 'strftime') and r.fecha_manufactura else ""

        # Comentario limpio
        comentario_limpio = r.descripcion_legible or (r.descripcion or "")

        valores_fila = [
            r.id_registro,
            f_reg_str,
            h_ins_str,
            str(r.lote or ""),
            str(r.num_parte or ""),
            str(r.proveedor or "N/A"),
            str(getattr(r, 'packing_slip', '') or "---"),
            str(getattr(r, 'bill_of_lading', '') or "---"),
            str(r.componente or "N/A"),
            str(r.inspector or "N/A"),
            str(r.estado or "").upper(),
            f"DEV #{r.num_desviacion}" if r.num_desviacion else "---",
            str(r.num_or or "---"),
            str(r.num_scar or "---"),
            str(r.cantidad_lote or ""),
            str(r.tipo_lote or ""),
            r.muestra_medible if r.muestra_medible is not None else 0,
            r.muestra_visual if r.muestra_visual is not None else 0,
            str(r.aql_medible or ""),
            str(r.aql_visual or ""),
            str(r.ppms_medibles or ""),
            str(r.ppms_totales or ""),
            f_man_str,
            comentario_limpio
        ]

        es_par = (fila_actual % 2 == 0)

        for col_idx, val in enumerate(valores_fila, start=1):
            cell = ws.cell(row=fila_actual, column=col_idx, value=val)
            cell.font = font_data
            cell.border = borde_fino

            # Fondo alternado sutil
            if es_par:
                cell.fill = fill_zebra

            # Alineación específica por columna
            if col_idx in [1, 2, 3, 4, 7, 8, 11, 12, 13, 14, 16, 17, 18, 23]:
                cell.alignment = align_center
            elif col_idx in [15, 19, 20, 21, 22]:
                cell.alignment = align_right
            else:
                cell.alignment = align_left

            # Resaltado especial para la columna de Estado (columna 11)
            if col_idx == 11:
                cell.alignment = align_center
                estado_str = str(val).upper()
                if estado_str in ['ACEPTADO', 'APROBADO']:
                    cell.font = font_aceptado
                    cell.fill = fill_aceptado
                elif estado_str == 'RECHAZADO':
                    cell.font = font_rechazado
                    cell.fill = fill_rechazado

        fila_actual += 1

    # 4. Ajustar ancho automático de columnas con holgura
    for col in ws.columns:
        max_len = 0
        col_letter = get_column_letter(col[0].column)
        for cell in col:
            # No tomar en cuenta las dos primeras filas fusionadas
            if cell.row in [1, 2]:
                continue
            v = str(cell.value or '')
            if len(v) > max_len:
                max_len = len(v)
        ws.column_dimensions[col_letter].width = max(max_len + 3, 11)

    # 5. Generar respuesta HTTP con archivo Excel
    nombre_archivo = f"Reporte_Inspecciones_Nidec_{datetime.now().strftime('%Y%m%d_%H%M')}.xlsx"
    response = HttpResponse(
        content_type='application/vnd.openxmlformats-officedocument.spreadsheetml.sheet'
    )
    response['Content-Disposition'] = f'attachment; filename="{nombre_archivo}"'
    wb.save(response)
    return response


@login_required(login_url='main:login')
@requiere_gerente_o_supervisor
@require_POST
def modificar_estado_ajax(request):
    """
    Endpoint AJAX para modificar el estado (dictamen) de una inspección ya concluida.
    Permite cambiar entre ACEPTADO / RECHAZADO, actualizar Núm. Desviación,
    Núm. OR, Núm. SCAR y registrar la justificación limpia (sin prefijo técnico Mod:)
    y registrar la auditoría en django_admin_log.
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
    elif request.POST.get('limpiar_desviacion') == '1' or not num_desviacion:
        registro.num_desviacion = None

    if int_or is not None:
        registro.num_or = int_or
    elif not num_or:
        registro.num_or = None

    if int_scar is not None:
        registro.num_scar = int_scar
    elif not num_scar:
        registro.num_scar = None

    # Guardar comentario limpio y legible en descripcion (máx 500 caracteres en BD)
    if motivo:
        nota = motivo[:500]
    else:
        nota = f"Cambio a {nuevo_estado}"[:500]

    registro.descripcion = nota

    resultado_skiplot = {'actualizado': False}
    try:
        registro.save()

        # Sincronizar fase del ciclo Skip-Lot (INTERRUMPIDO <-> SKIP_LOT) en adm_numeros
        try:
            from adm_numeros.views import sincronizar_fase_skiplot_por_dictamen
            resultado_skiplot = sincronizar_fase_skiplot_por_dictamen(
                num_parte=registro.num_parte,
                proveedor=registro.proveedor,
                nuevo_estado=nuevo_estado,
                estado_anterior=estado_anterior,
            )
        except Exception:
            resultado_skiplot = {'actualizado': False}

        # Trazabilidad nativa en django_admin_log
        if request.user.is_authenticated:
            try:
                ct = ContentType.objects.get_for_model(registro)
                extra_skiplot = ""
                if resultado_skiplot.get('actualizado'):
                    extra_skiplot = f" | Ciclo Skip-Lot: {resultado_skiplot.get('fase_anterior')} -> {resultado_skiplot.get('fase_nueva')}"
                LogEntry.objects.create(
                    user_id=request.user.id,
                    content_type_id=ct.pk,
                    object_id=str(registro.pk),
                    object_repr=f"Lote {registro.lote} (Parte {registro.num_parte})",
                    action_flag=CHANGE,
                    change_message=f"Dictamen modificado de {estado_anterior} a {nuevo_estado}. Autorizado: {autorizado_por}. Motivo: {nota}{extra_skiplot}"
                )
            except Exception:
                pass
    except Exception as e:
        return JsonResponse({
            'status': 'error',
            'message': f'Error al guardar en la base de datos: {str(e)}'
        }, status=500)

    msg_skiplot = ""
    if resultado_skiplot.get('actualizado'):
        msg_skiplot = f" Fase Skip-Lot actualizada a {resultado_skiplot.get('fase_nueva')}."

    return JsonResponse({
        'status': 'success',
        'message': f'Inspección #{registro.id_registro} (Lote: {registro.lote}) actualizada exitosamente de "{estado_anterior}" a "{nuevo_estado}".{msg_skiplot}',
        'skiplot': resultado_skiplot,
        'registro': {
            'id_registro': registro.id_registro,
            'lote': registro.lote,
            'num_parte': registro.num_parte,
            'estado': registro.estado,
            'estado_skiplot': resultado_skiplot.get('fase_nueva'),
            'num_desviacion': registro.num_desviacion or '---',
            'num_or': registro.num_or or '---',
            'num_scar': registro.num_scar or '---',
            'descripcion': registro.descripcion_legible or registro.descripcion or '---',
            'autorizado_por': autorizado_por
        }
    })


@login_required(login_url='main:login')
@requiere_gerente_o_supervisor
@require_POST
def modificar_lote_ajax(request):
    """
    Endpoint AJAX para modificar únicamente el número de lote de un registro
    de inspección en tblrec_registros sin requerir modificar otros campos.
    Registra la trazabilidad del cambio en django_admin_log.
    """
    id_registro = request.POST.get('id_registro', '').strip()
    nuevo_lote = request.POST.get('nuevo_lote', '').strip()

    if not id_registro:
        return JsonResponse({
            'status': 'error',
            'message': 'No se recibió el identificador del registro de inspección.'
        }, status=400)

    if not nuevo_lote:
        return JsonResponse({
            'status': 'error',
            'message': 'El número de lote no puede estar vacío.'
        }, status=400)

    nuevo_lote = nuevo_lote[:100]

    try:
        registro = RegistroInspeccion.objects.get(pk=id_registro)
    except RegistroInspeccion.DoesNotExist:
        return JsonResponse({
            'status': 'error',
            'message': f'No existe ningún registro de inspección con ID #{id_registro}.'
        }, status=404)

    lote_anterior = (registro.lote or '').strip()
    autorizado_por = obtener_usuario_actual(request)

    if lote_anterior == nuevo_lote:
        return JsonResponse({
            'status': 'success',
            'message': f'El número de lote del registro #{registro.id_registro} ya es "{nuevo_lote}".',
            'registro': {
                'id_registro': registro.id_registro,
                'lote_anterior': lote_anterior,
                'lote': registro.lote,
                'num_parte': registro.num_parte,
                'autorizado_por': autorizado_por,
            }
        })

    registro.lote = nuevo_lote

    try:
        registro.save()

        if request.user.is_authenticated:
            try:
                ct = ContentType.objects.get_for_model(registro)
                LogEntry.objects.create(
                    user_id=request.user.id,
                    content_type_id=ct.pk,
                    object_id=str(registro.pk),
                    object_repr=f"Lote {registro.lote} (Parte {registro.num_parte})",
                    action_flag=CHANGE,
                    change_message=f"Número de lote modificado de '{lote_anterior}' a '{nuevo_lote}' por {autorizado_por}."
                )
            except Exception:
                pass
    except Exception as e:
        return JsonResponse({
            'status': 'error',
            'message': f'Error al actualizar el lote en la base de datos: {str(e)}'
        }, status=500)

    return JsonResponse({
        'status': 'success',
        'message': f'Número de lote del registro #{registro.id_registro} actualizado de "{lote_anterior}" a "{nuevo_lote}".',
        'registro': {
            'id_registro': registro.id_registro,
            'lote_anterior': lote_anterior,
            'lote': registro.lote,
            'num_parte': registro.num_parte,
            'autorizado_por': autorizado_por,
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
            data = json.loads(resp.content.decode('utf-8'))
            if data.get('status') == 'success':
                lote = request.POST.get('lote', '').strip()
                cantidad = request.POST.get('cantidad', '1')
                registro = RegistroInspeccion.objects.filter(lote=lote).first()
                if registro:
                    ct = ContentType.objects.get_for_model(registro)
                    LogEntry.objects.create(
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


@login_required(login_url='main:login')
@permiso_modulo_requerido('acceso_reportes')
@require_GET
def obtener_detalles_inspeccion_ajax(request):
    """
    Endpoint AJAX para obtener las características inspeccionadas en `tblrec_inspecciones`
    asociadas a un `id_registro` seleccionado desde la tabla de reportes.
    """
    id_registro_raw = (request.GET.get('id_registro') or '').strip()

    if not id_registro_raw or not id_registro_raw.isdigit():
        return JsonResponse({
            'status': 'error',
            'message': 'Identificador de registro inválido o no proporcionado.'
        }, status=400)

    id_registro = int(id_registro_raw)
    registro = RegistroInspeccion.objects.filter(pk=id_registro).first()
    detalles_qs = DetalleInspeccion.objects.filter(id_registro=id_registro).order_by('id_inspeccion')

    if not registro and not detalles_qs.exists():
        return JsonResponse({
            'status': 'error',
            'message': f'No existe ningún registro de inspección con ID #{id_registro}.'
        }, status=404)

    detalles = []
    for det in detalles_qs:
        fecha_fmt = ''
        if det.fecha_registro:
            fecha_fmt = det.fecha_registro.strftime('%Y-%m-%d %H:%M')
        elif registro and registro.fecha:
            hora_str = registro.hora_inspeccion.strftime('%H:%M') if hasattr(registro.hora_inspeccion, 'strftime') else str(registro.hora_inspeccion or '')
            fecha_fmt = f"{registro.fecha} {hora_str}".strip()

        detalles.append({
            'id_inspeccion': det.id_inspeccion,
            'id_registro': det.id_registro,
            'lote': det.lote if det.lote is not None else (registro.lote if registro else ''),
            'num_parte': det.num_parte if det.num_parte is not None else (registro.num_parte if registro else ''),
            'componente': det.componente,
            'caracteristica': det.caracteristica or '',
            'lectura': det.lectura,
            'intervaloini': det.intervaloini,
            'intervalofin': det.intervalofin,
            'met_inspeccion': det.met_inspeccion or '',
            'estado': det.estado or '',
            'fecha_registro': fecha_fmt,
            'inspector': det.inspector if det.inspector is not None else (registro.inspector if registro else ''),
            'estado_registro': det.estado_registro if det.estado_registro is not None else (registro.estado if registro else ''),
            'descripcion': det.descripcion if det.descripcion is not None else '',
        })

    return JsonResponse({
        'status': 'success',
        'total': len(detalles),
        'registro': {
            'id_registro': id_registro,
            'lote': registro.lote if registro else (detalles[0]['lote'] if detalles else ''),
            'num_parte': registro.num_parte if registro else (detalles[0]['num_parte'] if detalles else ''),
            'estado': registro.estado if registro else (detalles[0]['estado_registro'] if detalles else ''),
            'inspector': registro.inspector if registro else (detalles[0]['inspector'] if detalles else ''),
        },
        'detalles': detalles,
    })
