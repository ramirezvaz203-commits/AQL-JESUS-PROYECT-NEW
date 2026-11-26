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
from django.db.models import Q, Count, Max
from django.db.models.functions import ExtractYear
from django.contrib.auth.decorators import login_required
from django.contrib.auth.models import User
from django.contrib.admin.models import LogEntry, CHANGE
from django.contrib.contenttypes.models import ContentType

import openpyxl
from openpyxl.styles import Font, PatternFill, Alignment, Border, Side
from openpyxl.utils import get_column_letter

from main.decorators import permiso_modulo_requerido, es_gerente_o_supervisor, requiere_gerente_o_supervisor
from reportes.models import (
    RegistroInspeccion,
    DetalleInspeccion,
    ConsecutivoRechazo,
    FolioDuplicadoError,
    obtener_siguiente_consecutivo_rechazo,
    registrar_consecutivo_rechazo,
)
from reportes.fir001 import (
    calcular_total_horas_hombre,
    construir_urls_redaccion_correo,
    extraer_datos_fir001,
    generar_workbook_fir001,
    obtener_proveedor_correo_por_dominio,
    parsear_correos_destinatarios,
    usuario_tiene_correo_valido,
)
from recepcion.models import HistRecibos
from listado_inspeccion.views_impresion import imprimir_etiqueta_ajax as imprimir_etiqueta_servicio
from nidec_aql_web.timezone_utils import ahora_local, convertir_a_hora_local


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


def _extraer_primer_nombre_y_apellido(user):
    """
    Retorna '<primer nombre> <primer apellido>' en una sola cadena a partir
    de `first_name` y `last_name` del usuario.
    """
    first_parts = (getattr(user, 'first_name', '') or '').strip().split()
    last_parts = (getattr(user, 'last_name', '') or '').strip().split()
    primer_nombre = first_parts[0] if first_parts else ''
    primer_apellido = last_parts[0] if last_parts else ''
    return ' '.join(p for p in (primer_nombre, primer_apellido) if p)


def enriquecer_registros_con_nombre_auditor(registros_lista):
    """
    Enriquece una lista o slice de RegistroInspeccion con `nombre_auditor`
    ('<primer nombre> <primer apellido>') consultando `auth.User` en una sola
    consulta SQL (O(1) queries).
    """
    if not registros_lista:
        return registros_lista

    inspectores = {
        str(r.inspector).strip()
        for r in registros_lista
        if getattr(r, 'inspector', None) and str(r.inspector).strip()
    }
    if not inspectores:
        for r in registros_lista:
            r.nombre_auditor = ''
        return registros_lista

    nombres_por_username = {}
    nombres_por_username_lower = {}
    for u in User.objects.filter(username__in=inspectores).only('username', 'first_name', 'last_name'):
        nombre = _extraer_primer_nombre_y_apellido(u)
        nombres_por_username[u.username] = nombre
        nombres_por_username_lower[u.username.lower()] = nombre

    for r in registros_lista:
        insp = str(getattr(r, 'inspector', '') or '').strip()
        if not insp:
            r.nombre_auditor = ''
        else:
            r.nombre_auditor = (
                nombres_por_username.get(insp)
                or nombres_por_username_lower.get(insp.lower())
                or ''
            )

    return registros_lista


def enriquecer_registros_con_conteo_rechazos(registros_lista):
    """
    Enriquece una lista o slice de RegistroInspeccion con `total_rechazos`
    contabilizando las lecturas rechazadas en `tblrec_inspecciones`
    (`Rechazado`, `Rechazada`, `MALO`, `MALA`) mediante una sola consulta SQL.
    """
    if not registros_lista:
        return registros_lista

    ids_registro = [
        r.id_registro
        for r in registros_lista
        if getattr(r, 'id_registro', None) is not None
    ]
    if not ids_registro:
        for r in registros_lista:
            r.total_rechazos = 0
        return registros_lista

    conteos = dict(
        DetalleInspeccion.objects.filter(id_registro__in=ids_registro)
        .filter(
            Q(estado__iexact='Rechazado')
            | Q(estado__iexact='Rechazada')
            | Q(estado__iexact='MALO')
            | Q(estado__iexact='MALA')
        )
        .values('id_registro')
        .annotate(total=Count('id_inspeccion'))
        .values_list('id_registro', 'total')
    )

    for r in registros_lista:
        r.total_rechazos = int(conteos.get(r.id_registro, 0) or 0)

    return registros_lista


def _obtener_inspectores_planta_20():
    """Retorna los usernames de usuarios asignados a Planta 20 (Embraco Monterrey)."""
    return list(
        User.objects.filter(perfil__planta=20)
        .exclude(username__isnull=True)
        .exclude(username='')
        .values_list('username', flat=True)
    )


def enriquecer_registros_con_planta(registros_lista):
    """
    Asigna `planta_codigo` (10 o 20) y `planta_nombre` legible a cada registro
    usando el campo `planta` almacenado o, en registros históricos sin dato,
    la planta asignada al auditor.
    """
    if not registros_lista:
        return registros_lista

    necesita_lookup = any(getattr(r, 'planta', None) not in (10, 20) for r in registros_lista)
    inspectores_mty_lower = (
        {u.strip().lower() for u in _obtener_inspectores_planta_20() if u and u.strip()}
        if necesita_lookup else set()
    )

    for r in registros_lista:
        planta_val = getattr(r, 'planta', None)
        if planta_val in (10, 20):
            codigo = planta_val
        else:
            insp = str(getattr(r, 'inspector', '') or '').strip().lower()
            codigo = 20 if insp and insp in inspectores_mty_lower else 10
        r.planta_codigo = codigo
        r.planta_nombre = '20 - Embraco Mty' if codigo == 20 else '10 - Reynosa'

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
    f_planta = params.get('planta', '').strip()
    f_sub_id = params.get('sub_id', '').strip()

    # Filtro por Sub-ID aleatorio de 6 dígitos (solo acepta dígitos para evitar consultas vacías inválidas)
    if f_sub_id:
        if f_sub_id.isdigit():
            queryset = queryset.filter(sub_id__icontains=f_sub_id)
        else:
            queryset = queryset.none()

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

    # Segmentación por planta:
    # - 20 (Embraco Monterrey): registros con planta=20 o históricos NULL cuyo auditor pertenezca a planta 20.
    # - 10 (Reynosa): registros con planta=10 o históricos NULL cuyo auditor no pertenezca a planta 20.
    if f_planta == '20':
        inspectores_mty = _obtener_inspectores_planta_20()
        if inspectores_mty:
            queryset = queryset.filter(
                Q(planta=20) | (Q(planta__isnull=True) & Q(inspector__in=inspectores_mty))
            )
        else:
            queryset = queryset.filter(planta=20)
    elif f_planta == '10':
        inspectores_mty = _obtener_inspectores_planta_20()
        if inspectores_mty:
            queryset = queryset.filter(
                Q(planta=10) | (Q(planta__isnull=True) & ~Q(inspector__in=inspectores_mty))
            )
        else:
            queryset = queryset.filter(Q(planta=10) | Q(planta__isnull=True))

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
    f_planta = request.GET.get('planta', '').strip()
    f_sub_id = request.GET.get('sub_id', '').strip()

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

    # Enriquecer únicamente los registros visibles de la página actual con datos de HistRecibos, nombre del auditor, planta y rechazos
    enriquecer_registros_con_histrecibos(registros_paginados.object_list)
    enriquecer_registros_con_nombre_auditor(registros_paginados.object_list)
    enriquecer_registros_con_conteo_rechazos(registros_paginados.object_list)
    enriquecer_registros_con_planta(registros_paginados.object_list)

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
    usuario_tiene_email, usuario_email = usuario_tiene_correo_valido(request.user)
    usuario_proveedor_correo = obtener_proveedor_correo_por_dominio(usuario_email)
    if usuario_tiene_email:
        fir001_correos_predeterminados, fir001_correos_sugerencias = _obtener_correos_sesion_fir001(request.session)
    else:
        fir001_correos_predeterminados, fir001_correos_sugerencias = [], []

    hay_filtros_activos = bool(
        f_lote or f_parte or f_proveedor or f_inspector or f_estado or
        f_desviacion or f_fecha_desde or f_fecha_hasta or
        f_packing_slip or f_bill_of_lading or f_planta or f_sub_id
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
        'f_planta': f_planta,
        'f_sub_id': f_sub_id,
        'hay_filtros_activos': hay_filtros_activos,
        'querystring_sin_page': querystring_sin_page,
        'querystring_export': querystring_export,
        'usuario_actual': usuario_actual,
        'puede_modificar': puede_modificar,
        'usuario_tiene_email': usuario_tiene_email,
        'usuario_email': usuario_email,
        'usuario_proveedor_correo': usuario_proveedor_correo,
        'fir001_correos_predeterminados': fir001_correos_predeterminados,
        'fir001_correos_sugerencias': fir001_correos_sugerencias,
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
    ws.merge_cells("A1:AA1")
    ws["A1"] = "NIDEC MOTORES REYNOSA • SISTEMA DE CONTROL DE CALIDAD AQL"
    ws["A1"].font = font_titulo
    ws["A1"].alignment = align_left

    ws.merge_cells("A2:AA2")
    fecha_reporte = ahora_local().strftime("%d/%m/%Y %H:%M")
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
        "NOMBRE",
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
        "TRAZABILIDAD / NOTAS",
        "PLANTA",
        "SUB-ID"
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
    enriquecer_registros_con_nombre_auditor(registros_export)
    enriquecer_registros_con_planta(registros_export)

    for r in registros_export:
        ws.row_dimensions[fila_actual].height = 20

        # Formatear fechas y horas en hora local operativa (America/Monterrey)
        f_reg_str = r.fecha.strftime("%d/%m/%Y") if hasattr(r.fecha, 'strftime') else str(r.fecha or '')
        h_ins_str = r.hora_inspeccion.strftime("%H:%M") if hasattr(r.hora_inspeccion, 'strftime') else str(r.hora_inspeccion or '')
        if hasattr(r.fecha_manufactura, 'strftime') and r.fecha_manufactura:
            f_man_local = convertir_a_hora_local(r.fecha_manufactura)
            f_man_str = f_man_local.strftime("%d/%m/%Y %H:%M")
        else:
            f_man_str = ""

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
            str(getattr(r, 'nombre_auditor', '') or "---"),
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
            comentario_limpio,
            str(getattr(r, 'planta_nombre', '10 - Reynosa')),
            r.sub_id if getattr(r, 'sub_id', None) else "---"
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
            if col_idx in [1, 2, 3, 4, 7, 8, 12, 13, 14, 15, 17, 18, 19, 24, 26, 27]:
                cell.alignment = align_center
            elif col_idx in [16, 20, 21, 22, 23]:
                cell.alignment = align_right
            else:
                cell.alignment = align_left

            # Resaltado especial para la columna de Estado (columna 12)
            if col_idx == 12:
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
    nombre_archivo = f"Reporte_Inspecciones_Nidec_{ahora_local().strftime('%Y%m%d_%H%M')}.xlsx"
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
                id_registro = parse_int_or_none(request.POST.get('id_registro'))
                lote = request.POST.get('lote', '').strip()
                cantidad = request.POST.get('cantidad', '1')
                # Priorizar búsqueda exacta por PK cuando se envía desde el modal de Reportes
                registro = (
                    RegistroInspeccion.objects.filter(pk=id_registro).first()
                    if id_registro else None
                ) or RegistroInspeccion.objects.filter(lote=lote).first()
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


def _filtrar_detalles_caracteristicas(params):
    """
    Valida y aplica los filtros (`num_parte`, `mes`, `anio`) sobre DetalleInspeccion.
    Retorna `(queryset, filtros_dict, error_message)`.
    """
    num_parte = (params.get('num_parte') or '').strip()
    mes_raw = (params.get('mes') or '').strip()
    anio_raw = (params.get('anio') or '').strip()

    mes_int = None
    if mes_raw:
        if not mes_raw.isdigit() or not (1 <= int(mes_raw) <= 12):
            return None, None, 'El filtro de mes debe ser un número entre 1 y 12.'
        mes_int = int(mes_raw)

    anio_int = None
    if anio_raw:
        if not anio_raw.isdigit() or len(anio_raw) != 4:
            return None, None, 'El filtro de año debe tener formato numérico de 4 dígitos (ej. 2026).'
        anio_int = int(anio_raw)

    qs = DetalleInspeccion.objects.all().order_by('-fecha_registro', '-id_registro', 'id_inspeccion')

    if num_parte:
        qs = qs.filter(num_parte__iexact=num_parte)
    if mes_int is not None:
        qs = qs.filter(fecha_registro__month=mes_int)
    if anio_int is not None:
        qs = qs.filter(fecha_registro__year=anio_int)

    filtros = {
        'num_parte': num_parte,
        'mes_int': mes_int,
        'anio_int': anio_int,
        'mes': str(mes_int) if mes_int is not None else '',
        'anio': str(anio_int) if anio_int is not None else '',
    }
    return qs, filtros, None


def _serializar_detalles_caracteristicas(items):
    """
    Serializa instancias de DetalleInspeccion aplicando respaldo de `proveedor`
    desde `RegistroInspeccion` en lote (O(1) queries) para registros históricos.
    """
    ids_registros = {
        det.id_registro for det in items
        if det.id_registro and not (det.proveedor or '').strip()
    }
    registros_map = {}
    if ids_registros:
        for reg in RegistroInspeccion.objects.filter(id_registro__in=ids_registros).only(
            'id_registro', 'proveedor', 'lote', 'num_parte', 'inspector', 'estado'
        ):
            registros_map[reg.id_registro] = reg

    detalles = []
    for det in items:
        reg_rel = registros_map.get(det.id_registro)
        proveedor_val = (det.proveedor or '').strip()
        if not proveedor_val and reg_rel:
            proveedor_val = (reg_rel.proveedor or '').strip()

        fecha_fmt = ''
        if det.fecha_registro:
            # Convertir timestamp UTC almacenado en tblrec_inspecciones a hora local de planta
            fecha_fmt = convertir_a_hora_local(det.fecha_registro).strftime('%Y-%m-%d %H:%M')

        detalles.append({
            'id_inspeccion': det.id_inspeccion,
            'id_registro': det.id_registro,
            'lote': det.lote if det.lote is not None else '',
            'num_parte': det.num_parte if det.num_parte is not None else '',
            'proveedor': proveedor_val,
            'componente': det.componente,
            'caracteristica': det.caracteristica or '',
            'lectura': det.lectura,
            'intervaloini': det.intervaloini,
            'intervalofin': det.intervalofin,
            'met_inspeccion': det.met_inspeccion or '',
            'estado': det.estado or '',
            'fecha_registro': fecha_fmt,
            'inspector': det.inspector or '',
            'estado_registro': det.estado_registro or '',
            'descripcion': det.descripcion or '',
        })
    return detalles


@login_required(login_url='main:login')
@permiso_modulo_requerido('acceso_reportes')
@require_GET
def detalles_caracteristicas_ajax(request):
    """
    Endpoint AJAX para consultar todas las características inspeccionadas en
    `tblrec_inspecciones` para un número de parte, con filtros opcionales de
    `num_parte`, `mes` y `anio`.
    """
    page_raw = request.GET.get('page', 1)

    try:
        per_page = int(request.GET.get('per_page', 100))
    except (TypeError, ValueError):
        per_page = 100
    if per_page not in (25, 50, 100, 200):
        per_page = 100

    qs, filtros, error_msg = _filtrar_detalles_caracteristicas(request.GET)
    if error_msg:
        return JsonResponse({'status': 'error', 'message': error_msg}, status=400)

    num_parte = filtros['num_parte']
    anio_int = filtros['anio_int']

    paginator = Paginator(qs, per_page)
    try:
        page_obj = paginator.page(page_raw)
    except PageNotAnInteger:
        page_obj = paginator.page(1)
    except EmptyPage:
        page_obj = paginator.page(paginator.num_pages)

    detalles = _serializar_detalles_caracteristicas(list(page_obj.object_list))

    # Opciones dinámicas para los filtros de la vista de detalles (num_parte, mes, año)
    partes_set = {
        p.strip() for p in DetalleInspeccion.objects.exclude(num_parte__isnull=True)
        .exclude(num_parte='')
        .values_list('num_parte', flat=True)
        .distinct()
        if p and p.strip()
    }
    partes_set.update(
        p.strip() for p in RegistroInspeccion.objects.exclude(num_parte__isnull=True)
        .exclude(num_parte='')
        .values_list('num_parte', flat=True)
        .distinct()
        if p and p.strip()
    )
    if num_parte:
        partes_set.add(num_parte)

    anios_set = {
        int(y) for y in DetalleInspeccion.objects.exclude(fecha_registro__isnull=True)
        .annotate(anio=ExtractYear('fecha_registro'))
        .values_list('anio', flat=True)
        .distinct()
        if y is not None
    }
    if anio_int is not None:
        anios_set.add(anio_int)
    if not anios_set:
        anios_set.add(ahora_local().year)

    return JsonResponse({
        'status': 'success',
        'total': paginator.count,
        'page': page_obj.number,
        'num_pages': paginator.num_pages,
        'per_page': per_page,
        'has_previous': page_obj.has_previous(),
        'has_next': page_obj.has_next(),
        'start_index': page_obj.start_index() if paginator.count else 0,
        'end_index': page_obj.end_index() if paginator.count else 0,
        'filtros': {
            'num_parte': filtros['num_parte'],
            'mes': filtros['mes'],
            'anio': filtros['anio'],
        },
        'opciones': {
            'num_partes': sorted(partes_set),
            'anios': sorted(anios_set, reverse=True),
        },
        'detalles': detalles,
    })


@login_required(login_url='main:login')
@permiso_modulo_requerido('acceso_reportes')
@require_GET
def exportar_detalles_excel_view(request):
    """
    Genera un archivo Excel (.xlsx) corporativo con las características inspeccionadas
    en `tblrec_inspecciones` filtradas por `num_parte`, `mes` y `anio`, incluyendo
    la columna `proveedor`.
    """
    qs, filtros, error_msg = _filtrar_detalles_caracteristicas(request.GET)
    if error_msg:
        return HttpResponse(error_msg, status=400)

    items_export = _serializar_detalles_caracteristicas(list(qs[:10000]))

    wb = openpyxl.Workbook()
    ws = wb.active
    ws.title = "Detalle Caracteristicas"
    ws.views.sheetView[0].showGridLines = True

    color_verde_nidec = "009B4A"
    color_verde_suave = "DCFCE7"
    color_rojo_suave = "FEE2E2"
    color_gris_borde = "CBD5E1"

    font_titulo = Font(name="Calibri", size=14, bold=True, color=color_verde_nidec)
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
        bottom=Side(style='thin', color=color_gris_borde),
    )

    align_center = Alignment(horizontal="center", vertical="center")
    align_left = Alignment(horizontal="left", vertical="center")
    align_right = Alignment(horizontal="right", vertical="center")

    ws.merge_cells("A1:P1")
    ws["A1"] = "NIDEC MOTORES REYNOSA • REPORTE DE CARACTERÍSTICAS INSPECCIONADAS"
    ws["A1"].font = font_titulo
    ws["A1"].alignment = align_left

    parte_label = filtros['num_parte'] or "Todos"
    mes_label = filtros['mes'] or "Todos"
    anio_label = filtros['anio'] or "Todos"
    fecha_reporte = ahora_local().strftime("%d/%m/%Y %H:%M")
    usuario_rep = obtener_usuario_actual(request)

    ws.merge_cells("A2:P2")
    ws["A2"] = (
        f"Num. Parte: {parte_label} | Mes: {mes_label} | Año: {anio_label} | "
        f"Generado el {fecha_reporte} por {usuario_rep} | Total registros: {len(items_export)}"
    )
    ws["A2"].font = font_subtitulo
    ws["A2"].alignment = align_left

    encabezados = [
        "id_inspeccion",
        "id_registro",
        "lote",
        "num_parte",
        "proveedor",
        "componente",
        "caracteristica",
        "lectura",
        "intervaloini",
        "intervalofin",
        "met_inspeccion",
        "estado",
        "fecha_registro",
        "inspector",
        "estado_registro",
        "descripcion",
    ]

    fila_header = 4
    ws.row_dimensions[fila_header].height = 24
    for col_idx, col_name in enumerate(encabezados, start=1):
        cell = ws.cell(row=fila_header, column=col_idx, value=col_name)
        cell.font = font_header
        cell.fill = fill_header
        cell.alignment = align_center
        cell.border = borde_fino

    fila_actual = 5
    for d in items_export:
        ws.row_dimensions[fila_actual].height = 20
        valores_fila = [
            d['id_inspeccion'],
            d['id_registro'],
            d['lote'],
            d['num_parte'],
            d['proveedor'] or "N/A",
            d['componente'],
            d['caracteristica'],
            d['lectura'],
            d['intervaloini'],
            d['intervalofin'],
            d['met_inspeccion'],
            d['estado'],
            d['fecha_registro'],
            d['inspector'],
            d['estado_registro'],
            d['descripcion'],
        ]

        es_par = (fila_actual % 2 == 0)
        for col_idx, val in enumerate(valores_fila, start=1):
            cell = ws.cell(row=fila_actual, column=col_idx, value=val)
            cell.font = font_data
            cell.border = borde_fino
            if es_par:
                cell.fill = fill_zebra

            if col_idx in (1, 2, 3, 6, 12, 13, 15):
                cell.alignment = align_center
            elif col_idx in (8, 9, 10):
                cell.alignment = align_right
            else:
                cell.alignment = align_left

            if col_idx in (12, 15):
                estado_str = str(val or "").strip().upper()
                if estado_str in ("ACEPTADO", "APROBADO", "BUENO"):
                    cell.font = font_aceptado
                    cell.fill = fill_aceptado
                elif estado_str in ("RECHAZADO", "MALO"):
                    cell.font = font_rechazado
                    cell.fill = fill_rechazado

        fila_actual += 1

    for col in ws.columns:
        max_len = 0
        col_letter = get_column_letter(col[0].column)
        for cell in col:
            if cell.row in (1, 2):
                continue
            v = str(cell.value if cell.value is not None else '')
            if len(v) > max_len:
                max_len = len(v)
        ws.column_dimensions[col_letter].width = max(max_len + 3, 12)

    parte_slug = re.sub(r'[^A-Za-z0-9_-]+', '_', filtros['num_parte']) if filtros['num_parte'] else 'Todos'
    nombre_archivo = f"Reporte_Caracteristicas_{parte_slug}_{ahora_local().strftime('%Y%m%d_%H%M')}.xlsx"
    response = HttpResponse(
        content_type='application/vnd.openxmlformats-officedocument.spreadsheetml.sheet'
    )
    response['Content-Disposition'] = f'attachment; filename="{nombre_archivo}"'
    wb.save(response)
    return response


def _registrar_auditoria_fir001(request, datos, accion_msg):
    """Registra en django_admin_log las acciones ejecutadas sobre FIR-001 cuando existe el registro."""
    if not getattr(request.user, 'is_authenticated', False):
        return
    id_reg = parse_int_or_none(datos.get('id_registro'))
    if not id_reg:
        return
    try:
        registro = RegistroInspeccion.objects.filter(pk=id_reg).first()
        if not registro:
            return
        ct = ContentType.objects.get_for_model(registro)
        LogEntry.objects.create(
            user_id=request.user.id,
            content_type_id=ct.pk,
            object_id=str(registro.pk),
            object_repr=f"Lote {registro.lote} (Parte {registro.num_parte})",
            action_flag=CHANGE,
            change_message=accion_msg[:500],
        )
    except Exception:
        pass


@login_required(login_url='main:login')
@permiso_modulo_requerido('acceso_reportes')
def obtener_folio_fir001_ajax(request):
    """
    Retorna por defecto el siguiente número de folio consecutivo disponible
    (`MAX(consecutivo) + 1`) en `tblrec_consecutivo_rechazos` (iniciando en 15475),
    incluso si se vuelve a abrir el modal para el mismo lote.
    """
    folio = obtener_siguiente_consecutivo_rechazo()
    return JsonResponse({
        'status': 'success',
        'folio': folio,
        'asignado': False,
    })


@login_required(login_url='main:login')
@permiso_modulo_requerido('acceso_reportes')
@require_POST
def generar_excel_fir001_view(request):
    """
    Registra el rechazo en `tblrec_consecutivo_rechazos` con el folio indicado
    (o el siguiente consecutivo disponible), evitando folios duplicados, y
    genera/descarga el archivo Excel `FIR-001 Rechazado <folio>.xlsx`.
    """
    datos = extraer_datos_fir001(request.POST)
    responsable_registro = datos.get('responsable') or datos.get('inspector') or ''

    try:
        registro_consecutivo = registrar_consecutivo_rechazo(
            folio=datos.get('folio'),
            numero_parte=datos.get('num_parte', ''),
            descripcion=datos.get('descripcion', ''),
            cantidad=datos.get('cantidad', ''),
            lote=datos.get('lote', ''),
            proveedor=datos.get('proveedor', ''),
            fecha_rechazo=datos.get('fecha', ''),
            defecto=datos.get('defecto', ''),
            responsable=responsable_registro,
        )
    except FolioDuplicadoError as exc:
        return JsonResponse({
            'status': 'error',
            'code': 'FOLIO_DUPLICADO',
            'message': str(exc),
            'siguiente_disponible': exc.siguiente_disponible,
        }, status=409)
    except ValueError as exc:
        return JsonResponse({
            'status': 'error',
            'code': 'FOLIO_INVALIDO',
            'message': str(exc),
        }, status=400)

    folio_asignado = registro_consecutivo.consecutivo
    datos['folio'] = str(folio_asignado)
    wb = generar_workbook_fir001(datos)
    _registrar_auditoria_fir001(
        request,
        datos,
        f"Generación de formato Excel FIR-001 Rechazado {datos['folio']} por {obtener_usuario_actual(request)}."
    )

    nombre_archivo = f"FIR-001 Rechazado {folio_asignado}.xlsx"
    response = HttpResponse(
        content_type='application/vnd.openxmlformats-officedocument.spreadsheetml.sheet'
    )
    response['Content-Disposition'] = f'attachment; filename="{nombre_archivo}"'
    response['X-FIR001-Folio'] = str(folio_asignado)
    wb.save(response)
    return response


FIR001_SESSION_CORREOS_KEY = 'fir001_correos_destinatarios'
FIR001_SESSION_SUGERENCIAS_KEY = 'fir001_correos_sugerencias'


def _obtener_correos_sesion_fir001(session):
    """Retorna `(activos, sugerencias)` validados desde la sesión del usuario."""
    if session is None:
        return [], []
    activos, _ = parsear_correos_destinatarios(session.get(FIR001_SESSION_CORREOS_KEY, []))
    sugerencias, _ = parsear_correos_destinatarios(session.get(FIR001_SESSION_SUGERENCIAS_KEY, []))
    vistos = {c.lower() for c in sugerencias}
    for c in activos:
        if c.lower() not in vistos:
            sugerencias.append(c)
            vistos.add(c.lower())
    return activos, sugerencias[:15]


def _guardar_correos_sesion_fir001(session, activos, sugerencias_extra=None):
    """Guarda en la sesión los destinatarios predeterminados y el historial de sugerencias."""
    if session is None:
        return [], []
    activos_validos, _ = parsear_correos_destinatarios(activos)
    _, prev_sugerencias = _obtener_correos_sesion_fir001(session)
    extras_validos, _ = parsear_correos_destinatarios(sugerencias_extra or [])

    sugerencias = []
    vistos = set()
    for correo in activos_validos + prev_sugerencias + extras_validos:
        clave = correo.lower()
        if clave not in vistos:
            vistos.add(clave)
            sugerencias.append(correo)
    sugerencias = sugerencias[:15]

    session[FIR001_SESSION_CORREOS_KEY] = activos_validos
    session[FIR001_SESSION_SUGERENCIAS_KEY] = sugerencias
    if hasattr(session, 'modified'):
        session.modified = True
    return activos_validos, sugerencias


@login_required(login_url='main:login')
@permiso_modulo_requerido('acceso_reportes')
@require_POST
def enviar_correo_fir001_ajax(request):
    """
    Valida al usuario remitente y a los destinatarios departamentales, genera el
    archivo Excel FIR-001 (.xlsx) y construye las URLs nativas de redacción
    (Gmail Web, Outlook Web y mailto:) para abrir el correo en el cliente del
    usuario junto con la descarga del Excel para adjuntarlo.
    Exclusivo para usuarios con correo electrónico registrado y válido en el sistema.
    """
    es_valido, email_remitente = usuario_tiene_correo_valido(request.user)
    if not es_valido:
        return JsonResponse({
            'status': 'error',
            'message': 'Acceso denegado: Su cuenta no tiene un correo electrónico registrado y válido en el sistema para enviar información a departamentos.'
        }, status=403)

    destinatarios_raw = request.POST.get('destinatarios', '')
    correos_validos, correos_invalidos = parsear_correos_destinatarios(destinatarios_raw)

    if correos_invalidos:
        return JsonResponse({
            'status': 'error',
            'message': f'Se detectaron correos inválidos: {", ".join(correos_invalidos)}'
        }, status=400)

    if not correos_validos:
        return JsonResponse({
            'status': 'error',
            'message': 'Debe agregar al menos un correo electrónico válido de departamento.'
        }, status=400)

    _guardar_correos_sesion_fir001(request.session, correos_validos)

    datos = extraer_datos_fir001(request.POST)
    folio_raw = (datos.get('folio') or '').strip()
    if folio_raw.isdigit() and int(folio_raw) > 0:
        folio_asignado = int(folio_raw)
    else:
        folio_asignado = obtener_siguiente_consecutivo_rechazo()
    datos['folio'] = str(folio_asignado)
    asunto = (
        f"[FIR-001 RECHAZADO] Parte {datos['num_parte'] or 'N/A'} | "
        f"Lote {datos['lote'] or 'N/A'} | Folio #{datos['folio']}"
    )

    proveedor = obtener_proveedor_correo_por_dominio(email_remitente)
    urls_correo = construir_urls_redaccion_correo(
        correos_validos,
        asunto,
        authuser=email_remitente,
    )
    url_redaccion = urls_correo.get(proveedor, urls_correo['outlook'])

    _registrar_auditoria_fir001(
        request,
        datos,
        f"Apertura de redacción de correo FIR-001 (Folio #{datos['folio']}) por {email_remitente} para: {', '.join(correos_validos)}."
    )

    return JsonResponse({
        'status': 'success',
        'message': f'Se abrió la redacción de correo para: {", ".join(correos_validos)}.',
        'folio': str(folio_asignado),
        'destinatarios': correos_validos,
        'asunto': asunto,
        'proveedor': proveedor,
        'url_redaccion': url_redaccion,
        'urls_correo': urls_correo,
    })


@login_required(login_url='main:login')
@permiso_modulo_requerido('acceso_reportes')
@require_POST
def guardar_correos_sesion_fir001_ajax(request):
    """
    Persiste en la sesión del usuario los correos destinatarios predeterminados
    y sugerencias recientes para el modal FIR-001.
    """
    es_valido, _ = usuario_tiene_correo_valido(request.user)
    if not es_valido:
        return JsonResponse({
            'status': 'error',
            'message': 'Su cuenta no tiene un correo registrado y válido en el sistema.'
        }, status=403)

    dest_raw = request.POST.get('destinatarios', '[]')
    sug_raw = request.POST.get('sugerencias', '[]')
    correos_validos, correos_invalidos = parsear_correos_destinatarios(dest_raw)
    if correos_invalidos:
        return JsonResponse({
            'status': 'error',
            'message': f'Correos inválidos o fuera de dominio permitido: {", ".join(correos_invalidos)}'
        }, status=400)

    sugerencias_validas, _ = parsear_correos_destinatarios(sug_raw)
    activos, sugerencias = _guardar_correos_sesion_fir001(
        request.session,
        correos_validos,
        sugerencias_extra=sugerencias_validas,
    )
    return JsonResponse({
        'status': 'success',
        'correos': activos,
        'sugerencias': sugerencias,
    })


@login_required(login_url='main:login')
@permiso_modulo_requerido('acceso_reportes')
@require_POST
def calcular_horas_hombre_fir001_ajax(request):
    """
    Calcula en el backend el total de horas hombre (`personas * horas`)
    para el modal FIR-001 cuando se ingresan las cifras.
    """
    personas = (request.POST.get('horas_personas', '') or '').strip()[:30]
    duracion = (request.POST.get('horas_duracion', '') or '').strip()[:30]
    total = calcular_total_horas_hombre(personas, duracion)

    return JsonResponse({
        'status': 'success',
        'horas_personas': personas,
        'horas_duracion': duracion,
        'horas_total': total,
    })


def _filtrar_consecutivo_rechazos(params):
    """
    Aplica los filtros de búsqueda (`folio`, `num_parte`, `lote`, `proveedor`, `q`)
    sobre `ConsecutivoRechazo` y retorna `(queryset, filtros_dict)`.
    """
    f_folio = (params.get('folio') or '').strip()
    f_parte = (params.get('num_parte') or '').strip()
    f_lote = (params.get('lote') or '').strip()
    f_proveedor = (params.get('proveedor') or '').strip()
    f_q = (params.get('q') or '').strip()

    queryset = ConsecutivoRechazo.objects.all().order_by('-consecutivo')

    if f_folio:
        if f_folio.isdigit():
            queryset = queryset.filter(consecutivo=int(f_folio))
        else:
            queryset = queryset.none()
    if f_parte:
        queryset = queryset.filter(numero_parte__icontains=f_parte)
    if f_lote:
        queryset = queryset.filter(lote__icontains=f_lote)
    if f_proveedor:
        queryset = queryset.filter(proveedor__icontains=f_proveedor)
    if f_q:
        condicion_q = (
            Q(numero_parte__icontains=f_q)
            | Q(descripcion__icontains=f_q)
            | Q(lote__icontains=f_q)
            | Q(proveedor__icontains=f_q)
            | Q(fecha_rechazo__icontains=f_q)
            | Q(defecto__icontains=f_q)
            | Q(responsable__icontains=f_q)
        )
        if f_q.isdigit():
            condicion_q = condicion_q | Q(consecutivo=int(f_q))
        queryset = queryset.filter(condicion_q)

    return queryset, {
        'f_folio': f_folio,
        'f_parte': f_parte,
        'f_lote': f_lote,
        'f_proveedor': f_proveedor,
        'f_q': f_q,
    }


@login_required(login_url='main:login')
@permiso_modulo_requerido('acceso_reportes')
def consecutivo_rechazos_view(request):
    """
    Vista paginada y filtrable de la tabla `tblrec_consecutivo_rechazos`,
    abierta en una pestaña dedicada desde el modal FIR-001.
    """
    queryset, filtros = _filtrar_consecutivo_rechazos(request.GET)

    try:
        per_page = int(request.GET.get('per_page', 50))
        if per_page not in (25, 50, 100, 200):
            per_page = 50
    except (ValueError, TypeError):
        per_page = 50

    paginator = Paginator(queryset, per_page)
    total_filtrados = paginator.count
    page_number = request.GET.get('page', 1)
    try:
        registros_paginados = paginator.page(page_number)
    except PageNotAnInteger:
        registros_paginados = paginator.page(1)
    except EmptyPage:
        registros_paginados = paginator.page(paginator.num_pages)

    try:
        page_range = paginator.get_elided_page_range(
            number=registros_paginados.number,
            on_each_side=2,
            on_ends=1,
        )
    except Exception:
        page_range = paginator.page_range

    query_params = request.GET.copy()
    query_params.pop('page', None)
    querystring_sin_page = query_params.urlencode()

    export_params = query_params.copy()
    export_params.pop('per_page', None)
    querystring_export = export_params.urlencode()

    total_registros = ConsecutivoRechazo.objects.count()
    ultimo_folio = ConsecutivoRechazo.objects.aggregate(max_f=Max('consecutivo')).get('max_f') or ConsecutivoRechazo.FOLIO_BASE_HISTORICO
    siguiente_folio = obtener_siguiente_consecutivo_rechazo()
    hay_filtros_activos = any(filtros.values())

    return render(request, 'reportes/consecutivo_rechazos.html', {
        'registros': registros_paginados,
        'page_range': page_range,
        'per_page': per_page,
        'total_registros': total_registros,
        'total_filtrados': total_filtrados,
        'ultimo_folio': ultimo_folio,
        'siguiente_folio': siguiente_folio,
        'hay_filtros_activos': hay_filtros_activos,
        'querystring_sin_page': querystring_sin_page,
        'querystring_export': querystring_export,
        **filtros,
    })


@login_required(login_url='main:login')
@permiso_modulo_requerido('acceso_reportes')
def exportar_consecutivo_rechazos_excel_view(request):
    """
    Exporta a Excel (.xlsx) los registros filtrados de `tblrec_consecutivo_rechazos`.
    """
    queryset, _ = _filtrar_consecutivo_rechazos(request.GET)

    wb = openpyxl.Workbook()
    ws = wb.active
    ws.title = "Consecutivo Rechazos"
    ws.freeze_panes = "A5"

    color_rojo_fir = "DC2626"
    color_gris_borde = "CBD5E1"
    font_titulo = Font(name="Calibri", size=14, bold=True, color=color_rojo_fir)
    font_subtitulo = Font(name="Calibri", size=10, italic=True, color="475569")
    font_header = Font(name="Calibri", size=11, bold=True, color="FFFFFF")
    font_data = Font(name="Calibri", size=10, color="0F172A")
    font_folio = Font(name="Calibri", size=10, bold=True, color="991B1B")

    fill_header = PatternFill(start_color=color_rojo_fir, end_color=color_rojo_fir, fill_type="solid")
    fill_zebra = PatternFill(start_color="F8FAFC", end_color="F8FAFC", fill_type="solid")
    borde_fino = Border(
        left=Side(style='thin', color=color_gris_borde),
        right=Side(style='thin', color=color_gris_borde),
        top=Side(style='thin', color=color_gris_borde),
        bottom=Side(style='thin', color=color_gris_borde),
    )

    align_center = Alignment(horizontal="center", vertical="center")
    align_left = Alignment(horizontal="left", vertical="center")
    align_left_wrap = Alignment(horizontal="left", vertical="center", wrap_text=True)

    ws.merge_cells("A1:I1")
    ws["A1"] = "NIDEC MOTORES REYNOSA • CONSECUTIVO DE RECHAZOS (FIR-001)"
    ws["A1"].font = font_titulo
    ws["A1"].alignment = align_left

    registros_lista = list(queryset[:20000])
    ws.merge_cells("A2:I2")
    fecha_reporte = ahora_local().strftime("%d/%m/%Y %H:%M")
    usuario_rep = obtener_usuario_actual(request)
    ws["A2"] = (
        f"Bitácora tblrec_consecutivo_rechazos | Generado el {fecha_reporte} por {usuario_rep} | "
        f"Registros exportados: {len(registros_lista)}"
    )
    ws["A2"].font = font_subtitulo
    ws["A2"].alignment = align_left

    encabezados = [
        "Consecutivo",
        "Número de Parte",
        "Descripción",
        "Cantidad",
        "Lote",
        "Proveedor",
        "Fecha de Rechazo",
        "Defecto",
        "Responsable",
    ]
    ws.row_dimensions[4].height = 26
    for col_idx, nombre_col in enumerate(encabezados, start=1):
        cell = ws.cell(row=4, column=col_idx, value=nombre_col)
        cell.font = font_header
        cell.fill = fill_header
        cell.alignment = align_center
        cell.border = borde_fino

    for idx_fila, reg in enumerate(registros_lista, start=5):
        ws.row_dimensions[idx_fila].height = 20
        valores = [
            reg.consecutivo,
            reg.numero_parte or "",
            reg.descripcion or "",
            reg.cantidad or "",
            reg.lote or "",
            reg.proveedor or "",
            reg.fecha_rechazo or "",
            reg.defecto or "",
            reg.responsable or "",
        ]
        es_par = (idx_fila % 2 == 0)
        for col_idx, val in enumerate(valores, start=1):
            cell = ws.cell(row=idx_fila, column=col_idx, value=val)
            cell.font = font_folio if col_idx == 1 else font_data
            cell.border = borde_fino
            if es_par:
                cell.fill = fill_zebra
            if col_idx in (1, 4, 5, 7):
                cell.alignment = align_center
            elif col_idx == 8:
                cell.alignment = align_left_wrap
            else:
                cell.alignment = align_left

    for col in ws.columns:
        max_len = 0
        col_letter = get_column_letter(col[0].column)
        for cell in col:
            if cell.row in (1, 2):
                continue
            largo = len(str(cell.value or ""))
            if largo > max_len:
                max_len = largo
        ws.column_dimensions[col_letter].width = min(max(max_len + 3, 12), 55)

    nombre_archivo = f"Consecutivo_Rechazos_Nidec_{ahora_local().strftime('%Y%m%d_%H%M')}.xlsx"
    response = HttpResponse(
        content_type='application/vnd.openxmlformats-officedocument.spreadsheetml.sheet'
    )
    response['Content-Disposition'] = f'attachment; filename="{nombre_archivo}"'
    wb.save(response)
    return response
