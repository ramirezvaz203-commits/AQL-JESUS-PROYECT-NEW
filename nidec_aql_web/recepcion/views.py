"""
=============================================================================
VISTAS: RECEPCIÓN Y GESTIÓN DE IMPORTACIONES DE ALMACÉN - NIDEC AQL
Carga masiva de archivos Excel, respaldo histórico (HistRecibos),
inyección operativa (MaterialInspec), definición de prioridad/tipo por número de parte,
trazabilidad de estado (Cargado para inspección / Inspeccionado Aprobado / Rechazado),
paginación avanzada y exportación a Excel (.xlsx).
=============================================================================
"""

import json
from datetime import datetime
import pandas as pd
from urllib.parse import urlencode

from django.shortcuts import render, redirect
from django.http import JsonResponse, HttpResponse, HttpResponseBadRequest
from django.views.decorators.csrf import ensure_csrf_cookie
from django.views.decorators.http import require_http_methods, require_POST
from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.db import transaction, models
from django.db.models import Q
from django.utils import timezone
from django.core.paginator import Paginator, EmptyPage, PageNotAnInteger

import openpyxl
from openpyxl.styles import Font, PatternFill, Alignment, Border, Side
from openpyxl.utils import get_column_letter

from main.decorators import permiso_modulo_requerido
from recepcion.models import HistRecibos
from listado_inspeccion.models import MaterialInspec
from reportes.models import RegistroInspeccion


# -----------------------------------------------------------------------------
# UTILIDADES DE NORMALIZACIÓN Y PARSEO PARA PANDAS
# -----------------------------------------------------------------------------

def normalizar_texto_col(col):
    """Limpia y estandariza nombres de columnas para comparación flexible."""
    if col is None:
        return ""
    return str(col).strip().lower().replace("_", " ").replace(".", "")


def buscar_columna(df, sinonimos):
    """
    Busca de manera flexible una columna dentro del DataFrame comparando
    una lista de sinónimos contra los encabezados normalizados.
    """
    columnas_map = {normalizar_texto_col(col): col for col in df.columns}
    for sin in sinonimos:
        sin_norm = normalizar_texto_col(sin)
        if sin_norm in columnas_map:
            return columnas_map[sin_norm]
    return None


def parse_seguro_fecha(val):
    """Convierte de forma segura cualquier formato de fecha o timestamp, respetando zona horaria."""
    if pd.isna(val) or val is None or str(val).strip() == '':
        return timezone.now()

    if isinstance(val, (pd.Timestamp, datetime)):
        if timezone.is_naive(val):
            return timezone.make_aware(val)
        return val

    try:
        dt = pd.to_datetime(val)
        if pd.isna(dt):
            return timezone.now()
        if timezone.is_naive(dt):
            return timezone.make_aware(dt)
        return dt
    except Exception:
        return timezone.now()


def parse_seguro_int(val, default=0):
    """Convierte de forma segura a entero sanitizando strings con comas o decimales."""
    if pd.isna(val) or val is None:
        return default
    try:
        return int(float(str(val).replace(',', '').strip()))
    except (ValueError, TypeError):
        return default


def parse_seguro_float(val, default=0.0):
    """Convierte de forma segura a punto flotante."""
    if pd.isna(val) or val is None:
        return default
    try:
        return float(str(val).replace(',', '').strip())
    except (ValueError, TypeError):
        return default


def parse_seguro_str(val, max_length=255, default=""):
    """Limpia y trunca cadenas de texto según la longitud permitida en la base de datos."""
    if pd.isna(val) or val is None:
        return default
    texto = str(val).strip()
    return texto[:max_length]


# -----------------------------------------------------------------------------
# SERVICIO DE RESOLUCIÓN DE ESTADOS Y TRAZABILIDAD RECEPCIÓN
# -----------------------------------------------------------------------------

class RegistroRecepcionDecorado:
    """
    Objeto enriquecido que encapsula un registro histórico de recepción
    (HistRecibos) unificado con su estado operativo actual en MaterialInspec
    y su dictamen de inspección final en RegistroInspeccion.
    """
    def __init__(self, hist, mat=None, reg=None):
        self.hist = hist
        self.id_material = hist.id_material
        self.id = hist.id_material
        self.mat_id = mat.id if mat else None
        self.Item = hist.item or ''
        self.s_transaction = hist.transaction or 'Receive'
        self.qty = int(hist.quantity or 0)
        self.quantity = hist.quantity or 0.0
        self.UOm = hist.uom or 'Each'
        self.Supplier = hist.supplier or 'N/A'
        self.DateT = hist.date
        self.fecha = hist.date

        # Prioridad y Tipo (Planta)
        if mat:
            self.Prioridad = mat.Prioridad or 2
            self.tipo = mat.tipo or 10
        elif reg:
            self.Prioridad = 2
            self.tipo = 10
        else:
            self.Prioridad = 2
            self.tipo = 10

        # Resolución de Estado de Inspección (Requisito clave)
        if mat:
            self.estado_inspeccion = "Cargado para inspección"
            self.estado_codigo = "cargado"
            self.es_inspeccionado = False
        elif reg:
            reg_estado_upper = (reg.estado or '').strip().upper()
            if reg_estado_upper in ['ACEPTADO', 'APROBADO']:
                self.estado_inspeccion = "Inspeccionado Aprobado"
                self.estado_codigo = "aprobado"
            elif reg_estado_upper == 'RECHAZADO':
                self.estado_inspeccion = "Inspeccionado Rechazado"
                self.estado_codigo = "rechazado"
            else:
                self.estado_inspeccion = f"Inspeccionado {reg.estado}"
                self.estado_codigo = "inspeccionado"
            self.es_inspeccionado = True
            self.lote_inspeccion = reg.lote
            self.dictamen_original = reg.estado
        else:
            # Si no está en MaterialInspec ni en registros específicos
            self.estado_inspeccion = "Cargado para inspección"
            self.estado_codigo = "cargado"
            self.es_inspeccionado = False


def obtener_registros_recepcion_resueltos(params=None, request=None):
    """
    Obtiene los registros históricos de recepción (tblrec_histrecibos),
    aplica filtros de búsqueda y resuelve el estado de inspección cruzando
    con tblrec_materialinspeccion y tblrec_registros de forma optimizada.
    """
    if params is None:
        params = {}

    f_item = params.get('item', '').strip()
    f_fecha = params.get('fecha', '').strip()
    f_proveedor = params.get('proveedor', '').strip()
    f_transaction = params.get('transaction', '').strip()
    f_prioridad = params.get('prioridad', '').strip()
    f_tipo = params.get('tipo', '').strip()
    f_estado = params.get('estado', '').strip()
    f_recientes = params.get('recientes', '').strip()
    busqueda_general = params.get('q', '').strip()

    # 1. Base Queryset de HistRecibos
    hist_qs = HistRecibos.objects.all().order_by('-id_material')

    # Filtro: Solo recién importados en la sesión actual
    ultimos_ids = []
    if request and hasattr(request, 'session'):
        ultimos_ids = request.session.get('ultimos_ids_importados', [])
        if f_recientes == '1' and ultimos_ids:
            hist_qs = hist_qs.filter(id_material__in=ultimos_ids)

    # Filtros a nivel SQL en HistRecibos
    if f_item:
        hist_qs = hist_qs.filter(item__icontains=f_item)

    if f_fecha:
        try:
            f_fecha_date = datetime.strptime(f_fecha, '%Y-%m-%d').date()
            hist_qs = hist_qs.filter(date__date=f_fecha_date)
        except (ValueError, TypeError):
            pass

    if f_proveedor:
        hist_qs = hist_qs.filter(supplier__icontains=f_proveedor)

    if f_transaction:
        hist_qs = hist_qs.filter(transaction__icontains=f_transaction)

    if busqueda_general:
        hist_qs = hist_qs.filter(
            Q(item__icontains=busqueda_general) |
            Q(supplier__icontains=busqueda_general) |
            Q(transaction__icontains=busqueda_general)
        )

    # 2. Cargar registros en memoria para cruce eficiente
    hists_lista = list(hist_qs)

    # Extraer items y cantidades únicas para pre-cargar MaterialInspec y RegistroInspeccion
    items_unicos = set()
    for h in hists_lista:
        if h.item:
            items_unicos.add(h.item.strip().upper())

    # Pre-cargar MaterialInspec activos
    mats_activos = list(MaterialInspec.objects.filter(Item__in=items_unicos).order_by('-id'))
    mat_por_clave = {}
    for m in mats_activos:
        k = (m.Item.strip().upper(), m.qty)
        if k not in mat_por_clave:
            mat_por_clave[k] = []
        mat_por_clave[k].append(m)

    # Pre-cargar RegistroInspeccion concluidos
    regs_concluidos = list(RegistroInspeccion.objects.filter(num_parte__in=items_unicos).order_by('-id_registro'))
    reg_por_item = {}
    for r in regs_concluidos:
        k_item = (r.num_parte or '').strip().upper()
        if k_item not in reg_por_item:
            reg_por_item[k_item] = []
        reg_por_item[k_item].append(r)

    # 3. Emparejamiento y Decoración de Estados
    used_mat_ids = set()
    used_reg_ids = set()
    decorados = []

    for h in hists_lista:
        item_str = (h.item or '').strip().upper()
        qty_val = int(h.quantity or 0)
        key_mat = (item_str, qty_val)

        # 3.1. Verificar si está en cola de inspección (MaterialInspec)
        mat_match = None
        if key_mat in mat_por_clave:
            for candidate in mat_por_clave[key_mat]:
                if candidate.id not in used_mat_ids:
                    mat_match = candidate
                    used_mat_ids.add(candidate.id)
                    break

        # 3.2. Verificar si está en historial de inspección (RegistroInspeccion)
        reg_match = None
        if not mat_match and item_str in reg_por_item:
            for candidate in reg_por_item[item_str]:
                if candidate.id_registro not in used_reg_ids:
                    reg_match = candidate
                    used_reg_ids.add(candidate.id_registro)
                    break

        # Fallback a último dictamen conocido de la pieza si ya concluyó
        if not mat_match and not reg_match and item_str in reg_por_item and reg_por_item[item_str]:
            reg_match = reg_por_item[item_str][0]

        obj = RegistroRecepcionDecorado(h, mat=mat_match, reg=reg_match)

        # 3.3. Filtros post-decoración (Prioridad, Tipo, Estado)
        if f_prioridad in ['1', '2'] and obj.Prioridad != int(f_prioridad):
            continue

        if f_tipo in ['10', '20'] and obj.tipo != int(f_tipo):
            continue

        if f_estado:
            f_est_lower = f_estado.lower()
            if f_est_lower == 'cargado' and obj.estado_codigo != 'cargado':
                continue
            elif f_est_lower == 'aprobado' and obj.estado_codigo != 'aprobado':
                continue
            elif f_est_lower == 'rechazado' and obj.estado_codigo != 'rechazado':
                continue

        decorados.append(obj)

    return decorados, ultimos_ids


# -----------------------------------------------------------------------------
# VISTA PRINCIPAL: PANEL DE GESTIÓN DE IMPORTACIONES
# -----------------------------------------------------------------------------

@login_required(login_url='main:login')
@permiso_modulo_requerido('acceso_recepcion')
@ensure_csrf_cookie
def panel_recepcion_view(request):
    """
    Muestra el panel de recepción de almacén:
    - GET: Renderiza el formulario de carga, filtros avanzados, paginación dinámica y tabla interactiva.
    - POST: Procesa el archivo Excel con pandas, asigna la prioridad y tipo definidos por el usuario
            (tanto a nivel general como personalizados por número de parte), guarda el respaldo en
            HistRecibos e inyecta los datos operativos en MaterialInspec.
    """
    if request.method == 'POST':
        archivo = request.FILES.get('archivo_excel')

        if not archivo:
            messages.error(request, "Por favor seleccione un archivo Excel (.xlsx o .xls) para importar.")
            return redirect('recepcion:panel')

        if not (archivo.name.endswith('.xlsx') or archivo.name.endswith('.xls')):
            messages.error(request, "Formato no válido. Debe subir un archivo con extensión .xlsx o .xls.")
            return redirect('recepcion:panel')

        # Capturar Prioridad y Tipo (Planta) por defecto
        prioridad_carga = parse_seguro_int(request.POST.get('prioridad_carga'), default=2)
        if prioridad_carga not in [1, 2]:
            prioridad_carga = 2

        tipo_carga = parse_seguro_int(request.POST.get('tipo_carga'), default=10)
        if tipo_carga not in [10, 20]:
            tipo_carga = 10

        try:
            # 1. Lectura del archivo con pandas
            df = pd.read_excel(archivo)

            # Limpiar nombres de columnas eliminando espacios en blanco en los extremos
            df.columns = [str(c).strip() for c in df.columns]

            # 2. Mapeo dinámico de columnas (soporta encabezados en inglés y español)
            col_item = buscar_columna(df, ['Item', 'ITEM', 'Numero de Parte', 'Numero_Parte', 'Num_Parte', 'Parte', 'Part', 'Part Number', 'Codigo'])
            col_qty = buscar_columna(df, ['Quantity', 'QTY', 'Qty', 'Cantidad', 'Cant', 'Cant.'])
            col_supp = buscar_columna(df, ['Supplier', 'Proveedor', 'Vendor', 'Nombre Proveedor', 'Supp'])
            col_date = buscar_columna(df, ['Date', 'Fecha', 'DateT', 'Fecha Recibo', 'Date Receipt', 'FechaT'])
            col_uom = buscar_columna(df, ['UOM', 'Uom', 'Unidad', 'Unit', 'U.M.'])
            col_trans = buscar_columna(df, ['Transaction', 'STransaction', 'Transaccion', 'Trans', 'Tipo Transaccion'])
            col_receipt = buscar_columna(df, ['Receipt', 'Recibo', 'Num Recibo', 'Receipt #'])
            col_bol = buscar_columna(df, ['Bill of lading', 'Bill of Lading', 'BOL', 'Guia'])
            col_pack = buscar_columna(df, ['Packing Slip', 'Packing_Slip', 'PackingSlip', 'Packing', 'Remision', 'Factura'])
            col_order = buscar_columna(df, ['Order', 'Orden', 'PO', 'Purchase Order', 'Num Orden'])
            col_rel = buscar_columna(df, ['Rel', 'Release', 'Liberacion'])
            col_line = buscar_columna(df, ['Line', 'Linea', 'Line #'])
            col_ship = buscar_columna(df, ['Ship', 'Embarque', 'Shipment'])

            # Validación: La columna de Item es obligatoria
            if not col_item:
                messages.error(
                    request,
                    "No se encontró la columna obligatoria de 'Item' o 'Número de Parte' en el archivo. "
                    f"Columnas detectadas en el Excel: {list(df.columns)}"
                )
                return redirect('recepcion:panel')

            # Descartar filas vacías o donde el Item esté en blanco
            df = df.dropna(subset=[col_item])
            df = df[df[col_item].astype(str).str.strip() != '']

            if df.empty:
                messages.warning(request, "El archivo Excel no contiene filas con datos válidos de materiales.")
                return redirect('recepcion:panel')

            # 3. Guardado en Bloque dentro de una Transacción Atómica
            with transaction.atomic():
                # A) Creación de respaldo en HistRecibos (tblrec_histrecibos)
                hist_objs = []
                for _, row in df.iterrows():
                    hist_objs.append(HistRecibos(
                        transaction=parse_seguro_str(row.get(col_trans), 255, default='Receive'),
                        date=parse_seguro_fecha(row.get(col_date)),
                        receipt=parse_seguro_float(row.get(col_receipt)),
                        uom=parse_seguro_str(row.get(col_uom), 255, default='Each'),
                        item=parse_seguro_str(row.get(col_item), 255).upper(),
                        quantity=parse_seguro_float(row.get(col_qty)),
                        bill_of_lading=parse_seguro_str(row.get(col_bol), 10),
                        packing_slip=parse_seguro_str(row.get(col_pack), 255),
                        order=parse_seguro_float(row.get(col_order)),
                        rel=parse_seguro_str(row.get(col_rel), 255),
                        line=parse_seguro_float(row.get(col_line)),
                        ship=parse_seguro_str(row.get(col_ship), 255),
                        supplier=parse_seguro_str(row.get(col_supp), 255)
                    ))
                HistRecibos.objects.bulk_create(hist_objs)

                # B) Inyección operativa en MaterialInspec (tblrec_materialinspeccion)
                max_id = MaterialInspec.objects.aggregate(models.Max('id'))['id__max'] or 0

                material_objs = []
                ids_creados = []
                partes_configuradas_conteo = set()

                for idx, (_, row) in enumerate(df.iterrows()):
                    next_id = max_id + 1 + idx
                    fecha_dt = parse_seguro_fecha(row.get(col_date))
                    item_val = parse_seguro_str(row.get(col_item), 25).upper()
                    qty_val = parse_seguro_int(row.get(col_qty))
                    supp_val = parse_seguro_str(row.get(col_supp), 60)
                    uom_val = parse_seguro_str(row.get(col_uom), 20, default='Each')
                    trans_val = parse_seguro_str(row.get(col_trans), 20, default='Receive')

                    # REQUISITO DINÁMICO: Detección y selección personalizada por número de parte
                    prio_post_key = f"prio_{item_val}"
                    tipo_post_key = f"tipo_{item_val}"

                    if prio_post_key in request.POST:
                        prio_asignada = parse_seguro_int(request.POST.get(prio_post_key), default=prioridad_carga)
                        if prio_asignada not in [1, 2]:
                            prio_asignada = prioridad_carga
                    else:
                        prio_asignada = prioridad_carga

                    if tipo_post_key in request.POST:
                        tipo_asignado = parse_seguro_int(request.POST.get(tipo_post_key), default=tipo_carga)
                        if tipo_asignado not in [10, 20]:
                            tipo_asignado = tipo_carga
                    else:
                        tipo_asignado = tipo_carga

                    partes_configuradas_conteo.add(item_val)

                    material_objs.append(MaterialInspec(
                        id=next_id,
                        Item=item_val,
                        qty=qty_val,
                        Supplier=supp_val,
                        DateT=fecha_dt,
                        Prioridad=prio_asignada,
                        UOm=uom_val,
                        s_transaction=trans_val,
                        tipo=tipo_asignado,
                        fecha=fecha_dt
                    ))
                    ids_creados.append(next_id)

                MaterialInspec.objects.bulk_create(material_objs)

            # Guardamos en la sesión los IDs de HistRecibos recién importados
            ultimos_hists_ids = list(HistRecibos.objects.order_by('-id_material')[:len(hist_objs)].values_list('id_material', flat=True))
            request.session['ultimos_ids_importados'] = ultimos_hists_ids
            request.session.modified = True

            messages.success(
                request,
                f"¡Importación completada con éxito! Se cargaron {len(material_objs)} filas en almacén correspondientes "
                f"a {len(partes_configuradas_conteo)} números de parte distintos con su prioridad y planta asignadas."
            )
            return redirect('recepcion:panel')

        except Exception as e:
            messages.error(request, f"Error durante el procesamiento del archivo Excel: {str(e)}")
            return redirect('recepcion:panel')

    # -------------------------------------------------------------------------
    # Manejo de GET: Filtros, Resolución de Estados y Paginación
    # -------------------------------------------------------------------------
    f_item = request.GET.get('item', '').strip()
    f_fecha = request.GET.get('fecha', '').strip()
    f_proveedor = request.GET.get('proveedor', '').strip()
    f_transaction = request.GET.get('transaction', '').strip()
    f_prioridad = request.GET.get('prioridad', '').strip()
    f_tipo = request.GET.get('tipo', '').strip()
    f_estado = request.GET.get('estado', '').strip()
    f_recientes = request.GET.get('recientes', '').strip()
    busqueda_general = request.GET.get('q', '').strip()

    # Tamaño de página seleccionable (10, 25, 50, 100)
    per_page_str = request.GET.get('per_page', '25').strip()
    try:
        per_page = int(per_page_str)
        if per_page not in [10, 25, 50, 100]:
            per_page = 25
    except (ValueError, TypeError):
        per_page = 25

    # Obtener registros completos enriquecidos con su estado en tblrec_registros y tblrec_materialinspeccion
    todos_decorados, ultimos_ids = obtener_registros_recepcion_resueltos(request.GET, request=request)
    total_filtrados = len(todos_decorados)

    # Métricas para las tarjetas superiores
    total_registros_global = HistRecibos.objects.count()
    total_urgentes = sum(1 for r in todos_decorados if r.Prioridad == 1)
    total_normales = sum(1 for r in todos_decorados if r.Prioridad == 2)
    total_reynosa = sum(1 for r in todos_decorados if r.tipo == 10)
    total_embraco = sum(1 for r in todos_decorados if r.tipo == 20)

    # Métricas de Estado
    total_cargados = sum(1 for r in todos_decorados if r.estado_codigo == 'cargado')
    total_aprobados = sum(1 for r in todos_decorados if r.estado_codigo == 'aprobado')
    total_rechazados = sum(1 for r in todos_decorados if r.estado_codigo == 'rechazado')

    # Paginación
    paginator = Paginator(todos_decorados, per_page)
    page_number = request.GET.get('page', 1)
    try:
        registros_paginados = paginator.page(page_number)
    except PageNotAnInteger:
        registros_paginados = paginator.page(1)
    except EmptyPage:
        registros_paginados = paginator.page(paginator.num_pages)

    # Rango de páginas con elipses amigables
    try:
        page_range = paginator.get_elided_page_range(
            number=registros_paginados.number,
            on_each_side=2,
            on_ends=1
        )
    except Exception:
        page_range = paginator.page_range

    # Construir querystrings
    params_copia = request.GET.copy()
    if 'page' in params_copia:
        params_copia.pop('page')
    querystring_sin_page = params_copia.urlencode()
    querystring_export = params_copia.urlencode()

    # Listados sugeridos para autocompletar filtros
    proveedores_sugeridos = list(
        HistRecibos.objects.exclude(supplier__isnull=True).exclude(supplier='')
        .values_list('supplier', flat=True).distinct()[:35]
    )
    transacciones_sugeridas = list(
        HistRecibos.objects.exclude(transaction__isnull=True).exclude(transaction='')
        .values_list('transaction', flat=True).distinct()[:15]
    )

    hay_filtros_activos = bool(
        f_item or f_fecha or f_proveedor or f_transaction or f_prioridad or f_tipo or f_estado or f_recientes or busqueda_general
    )

    planta_usuario = 10
    if request.user.is_authenticated:
        perfil = getattr(request.user, 'perfil', None)
        if perfil:
            planta_usuario = perfil.planta

    context = {
        'registros': registros_paginados,
        'page_range': page_range,
        'per_page': per_page,
        'total_registros': total_registros_global,
        'total_filtrados': total_filtrados,
        'total_urgentes': total_urgentes,
        'total_normales': total_normales,
        'total_reynosa': total_reynosa,
        'total_embraco': total_embraco,
        'total_cargados': total_cargados,
        'total_aprobados': total_aprobados,
        'total_rechazados': total_rechazados,
        'planta_usuario': planta_usuario,
        'f_item': f_item,
        'f_fecha': f_fecha,
        'f_proveedor': f_proveedor,
        'f_transaction': f_transaction,
        'f_prioridad': f_prioridad,
        'f_tipo': f_tipo,
        'f_estado': f_estado,
        'f_recientes': f_recientes,
        'busqueda_general': busqueda_general,
        'hay_filtros_activos': hay_filtros_activos,
        'ultimos_ids': ultimos_ids,
        'conteo_mostrados': len(registros_paginados),
        'querystring_sin_page': querystring_sin_page,
        'querystring_export': querystring_export,
        'proveedores_sugeridos': proveedores_sugeridos,
        'transacciones_sugeridas': transacciones_sugeridas,
    }

    return render(request, 'recepcion/panel_recepcion.html', context)


# -----------------------------------------------------------------------------
# API AJAX: PREVISUALIZACIÓN Y ANÁLISIS DE MATERIALES EN ARCHIVO EXCEL
# -----------------------------------------------------------------------------

@require_POST
def api_analizar_archivo_excel(request):
    """
    Endpoint AJAX para previsualizar el archivo Excel antes de importarlo:
    - Detecta cuántas filas tiene cada número de parte en el archivo.
    - Calcula la cantidad total acumulada y proveedor de cada parte.
    - Permite al usuario seleccionar para cada número de parte si es URGENTE o NORMAL
      y si es Planta 10 (Reynosa) o Planta 20 (Embraco Monterrey).
    """
    archivo = request.FILES.get('archivo_excel')

    if not archivo:
        return JsonResponse({
            'status': 'error',
            'mensaje': 'No se recibió ningún archivo para analizar.'
        }, status=400)

    if not (archivo.name.endswith('.xlsx') or archivo.name.endswith('.xls')):
        return JsonResponse({
            'status': 'error',
            'mensaje': 'Formato no soportado. Debe ser un archivo .xlsx o .xls.'
        }, status=400)

    try:
        df = pd.read_excel(archivo)
        df.columns = [str(c).strip() for c in df.columns]

        col_item = buscar_columna(df, ['Item', 'ITEM', 'Numero de Parte', 'Numero_Parte', 'Num_Parte', 'Parte', 'Part', 'Part Number', 'Codigo'])
        col_qty = buscar_columna(df, ['Quantity', 'QTY', 'Qty', 'Cantidad', 'Cant', 'Cant.'])
        col_supp = buscar_columna(df, ['Supplier', 'Proveedor', 'Vendor', 'Nombre Proveedor', 'Supp'])

        if not col_item:
            return JsonResponse({
                'status': 'error',
                'mensaje': f"No se encontró la columna de 'Item' o 'Número de Parte'. Columnas en archivo: {list(df.columns)}"
            }, status=400)

        df = df.dropna(subset=[col_item])
        df = df[df[col_item].astype(str).str.strip() != '']

        if df.empty:
            return JsonResponse({
                'status': 'error',
                'mensaje': 'El archivo no contiene filas válidas de materiales.'
            }, status=400)

        # Agrupar por número de parte para resumir filas y cantidades
        partes_resumen = []
        for item, group in df.groupby(col_item):
            item_nombre = str(item).strip().upper()
            filas_conteo = len(group)

            cant_total = 0.0
            if col_qty and col_qty in group:
                try:
                    cant_total = float(group[col_qty].sum())
                except Exception:
                    cant_total = 0.0

            proveedor_str = 'N/A'
            if col_supp and col_supp in group:
                primer_prov = group[col_supp].dropna().iloc[0] if not group[col_supp].dropna().empty else 'N/A'
                proveedor_str = str(primer_prov).strip()

            partes_resumen.append({
                'item': item_nombre,
                'filas': filas_conteo,
                'cantidad_total': cant_total,
                'proveedor': proveedor_str,
                'prioridad_default': 2, # Normal
                'tipo_default': 10      # 10 Reynosa
            })

        # Ordenar por cantidad de filas descendente (las más repetidas primero)
        partes_resumen.sort(key=lambda x: x['filas'], reverse=True)

        return JsonResponse({
            'status': 'success',
            'nombre_archivo': archivo.name,
            'total_filas': int(len(df)),
            'total_partes': len(partes_resumen),
            'partes': partes_resumen
        })

    except Exception as e:
        return JsonResponse({
            'status': 'error',
            'mensaje': f'Error al analizar el archivo Excel: {str(e)}'
        }, status=500)


# -----------------------------------------------------------------------------
# EXPORTACIÓN A EXCEL CORPORATIVO (.XLSX) CON INFORMACIÓN FILTRADA
# -----------------------------------------------------------------------------

@login_required(login_url='main:login')
@permiso_modulo_requerido('acceso_recepcion')
def exportar_excel_recepcion_view(request):
    """
    Genera y descarga un archivo Excel corporativo (.xlsx) con los datos
    filtrados de recepción, incluyendo ID, Item, Planta, Cantidad, UOM,
    Proveedor, Prioridad, Fecha de Recibo y el Estado de Inspección.
    """
    decorados, _ = obtener_registros_recepcion_resueltos(request.GET, request=request)

    wb = openpyxl.Workbook()
    ws = wb.active
    ws.title = "Recepción de Materiales"
    ws.views.sheetView[0].showGridLines = True

    # Paleta de colores institucionales Nidec
    color_verde_nidec = "009B4A"
    color_verde_suave = "DCFCE7"
    color_rojo_suave = "FEE2E2"
    color_azul_suave = "E0F2FE"
    color_gris_borde = "CBD5E1"

    # Fuentes y estilos
    font_titulo = Font(name="Calibri", size=14, bold=True, color="009B4A")
    font_subtitulo = Font(name="Calibri", size=10, italic=True, color="475569")
    font_header = Font(name="Calibri", size=11, bold=True, color="FFFFFF")
    font_data = Font(name="Calibri", size=10, color="0F172A")
    font_aprobado = Font(name="Calibri", size=10, bold=True, color="166534")
    font_rechazado = Font(name="Calibri", size=10, bold=True, color="991B1B")
    font_cargado = Font(name="Calibri", size=10, bold=True, color="0369A1")

    fill_header = PatternFill(start_color=color_verde_nidec, end_color=color_verde_nidec, fill_type="solid")
    fill_aprobado = PatternFill(start_color=color_verde_suave, end_color=color_verde_suave, fill_type="solid")
    fill_rechazado = PatternFill(start_color=color_rojo_suave, end_color=color_rojo_suave, fill_type="solid")
    fill_cargado = PatternFill(start_color=color_azul_suave, end_color=color_azul_suave, fill_type="solid")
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
    ws.merge_cells("A1:J1")
    ws["A1"] = "NIDEC MOTORES REYNOSA &bull; RECEPCIÓN E IMPORTACIONES DE ALMACÉN"
    ws["A1"].font = font_titulo
    ws["A1"].alignment = align_left

    ws.merge_cells("A2:J2")
    fecha_reporte = datetime.now().strftime("%d/%m/%Y %H:%M")
    usuario_rep = getattr(request.user, 'username', 'Almacén de Calidad')
    ws["A2"] = f"Reporte de Lotes en Recepción | Generado el {fecha_reporte} por {usuario_rep} | Total registros: {len(decorados)}"
    ws["A2"].font = font_subtitulo
    ws["A2"].alignment = align_left

    # 2. Encabezados de columnas
    encabezados = [
        "ID",
        "ITEM (NÚMERO DE PARTE)",
        "TIPO / PLANTA",
        "TRANSACTION",
        "CANTIDAD",
        "UOM",
        "PROVEEDOR",
        "PRIORIDAD",
        "FECHA RECIBO",
        "ESTADO INSPECCIÓN"
    ]

    fila_header = 4
    ws.row_dimensions[fila_header].height = 26

    for col_idx, col_name in enumerate(encabezados, start=1):
        cell = ws.cell(row=fila_header, column=col_idx, value=col_name)
        cell.font = font_header
        cell.fill = fill_header
        cell.alignment = align_center
        cell.border = borde_fino

    # 3. Llenado de filas de datos
    fila_actual = 5
    for reg in decorados:
        ws.row_dimensions[fila_actual].height = 20

        fecha_str = reg.DateT.strftime("%d/%m/%Y %H:%M") if hasattr(reg.DateT, 'strftime') and reg.DateT else "Sin fecha"
        planta_str = "10 - Reynosa" if reg.tipo == 10 else "20 - Embraco Mty"
        prio_str = "URGENTE" if reg.Prioridad == 1 else "NORMAL"

        valores_fila = [
            reg.id_material,
            reg.Item,
            planta_str,
            reg.s_transaction,
            reg.qty,
            reg.UOm,
            reg.Supplier,
            prio_str,
            fecha_str,
            reg.estado_inspeccion
        ]

        es_par = (fila_actual % 2 == 0)

        for col_idx, val in enumerate(valores_fila, start=1):
            cell = ws.cell(row=fila_actual, column=col_idx, value=val)
            cell.font = font_data
            cell.border = borde_fino

            if es_par:
                cell.fill = fill_zebra

            if col_idx in [1, 3, 4, 6, 8, 9]:
                cell.alignment = align_center
            elif col_idx == 5:
                cell.alignment = align_right
            else:
                cell.alignment = align_left

            # Resaltado especial de la columna Estado (columna 10)
            if col_idx == 10:
                cell.alignment = align_center
                if reg.estado_codigo == 'aprobado':
                    cell.font = font_aprobado
                    cell.fill = fill_aprobado
                elif reg.estado_codigo == 'rechazado':
                    cell.font = font_rechazado
                    cell.fill = fill_rechazado
                else:
                    cell.font = font_cargado
                    cell.fill = fill_cargado

        fila_actual += 1

    # 4. Ajuste automático de ancho de columnas
    for col in ws.columns:
        max_len = 0
        col_letter = get_column_letter(col[0].column)
        for cell in col:
            if cell.row in [1, 2]:
                continue
            v = str(cell.value or '')
            if len(v) > max_len:
                max_len = len(v)
        ws.column_dimensions[col_letter].width = max(max_len + 3, 11)

    nombre_archivo = f"Recepcion_Materiales_Nidec_{datetime.now().strftime('%Y%m%d_%H%M')}.xlsx"
    response = HttpResponse(
        content_type='application/vnd.openxmlformats-officedocument.spreadsheetml.sheet'
    )
    response['Content-Disposition'] = f'attachment; filename="{nombre_archivo}"'
    wb.save(response)
    return response


# -----------------------------------------------------------------------------
# API AJAX: ACTUALIZACIÓN INLINE EN TIEMPO REAL
# -----------------------------------------------------------------------------

@require_http_methods(["POST"])
def api_actualizar_material(request):
    """
    Recibe peticiones AJAX (fetch) para actualizar en tiempo real un campo
    específico (Prioridad, tipo, qty, Supplier, s_transaction) de un registro
    en MaterialInspec y/o HistRecibos.

    SEGURIDAD: El campo 'Item' (Número de Parte) está estrictamente protegido contra modificación.
    """
    try:
        if request.content_type == 'application/json':
            datos = json.loads(request.body.decode('utf-8'))
        else:
            datos = request.POST

        material_id = datos.get('id')
        campo = str(datos.get('campo', '')).strip()
        nuevo_valor = datos.get('valor')

        if not material_id:
            return JsonResponse({
                'status': 'error',
                'mensaje': 'Falta el identificador del registro (id).'
            }, status=400)

        # REQUISITO EXPLÍCITO: Bloquear cualquier intento de modificar el número de Item
        if campo.lower() == 'item':
            return JsonResponse({
                'status': 'error',
                'mensaje': 'El Número de Item es un identificador protegido de almacén y no puede ser modificado.'
            }, status=403)

        # Mapeo de campos permitidos
        campos_permitidos = {
            'qty': 'qty',
            'Quantity': 'qty',
            'Supplier': 'Supplier',
            'supplier': 'Supplier',
            'Prioridad': 'Prioridad',
            'prioridad': 'Prioridad',
            'tipo': 'tipo',
            'Tipo': 'tipo',
            's_transaction': 's_transaction',
            'transaction': 's_transaction',
            'Transaction': 's_transaction',
            'STransaction': 's_transaction',
        }

        if campo not in campos_permitidos:
            return JsonResponse({
                'status': 'error',
                'mensaje': f"El campo '{campo}' no es editable o está protegido."
            }, status=400)

        nombre_campo_modelo = campos_permitidos[campo]
        valor_limpio = None

        # Validación y saneamiento por tipo de dato
        if nombre_campo_modelo == 'Prioridad':
            try:
                valor_limpio = int(nuevo_valor)
                if valor_limpio not in [1, 2]:
                    return JsonResponse({
                        'status': 'error',
                        'mensaje': 'Prioridad inválida. Debe ser 1 (URGENTE) o 2 (NORMAL).'
                    }, status=400)
            except (ValueError, TypeError):
                return JsonResponse({
                    'status': 'error',
                    'mensaje': 'El valor de prioridad debe ser numérico (1 o 2).'
                }, status=400)

        elif nombre_campo_modelo == 'tipo':
            try:
                valor_limpio = int(nuevo_valor)
                if valor_limpio not in [10, 20]:
                    return JsonResponse({
                        'status': 'error',
                        'mensaje': 'Tipo inválido. Debe ser 10 (Reynosa) o 20 (Embraco Monterrey).'
                    }, status=400)
            except (ValueError, TypeError):
                return JsonResponse({
                    'status': 'error',
                    'mensaje': 'El valor de tipo debe ser numérico (10 o 20).'
                }, status=400)

        elif nombre_campo_modelo == 'qty':
            try:
                valor_limpio = parse_seguro_int(nuevo_valor, default=None)
                if valor_limpio is None or valor_limpio < 0:
                    return JsonResponse({
                        'status': 'error',
                        'mensaje': 'La cantidad debe ser un número entero positivo.'
                    }, status=400)
            except Exception:
                return JsonResponse({
                    'status': 'error',
                    'mensaje': 'Formato de cantidad inválido.'
                }, status=400)

        elif nombre_campo_modelo == 'Supplier':
            valor_limpio = str(nuevo_valor or '').strip()[:60]

        elif nombre_campo_modelo == 's_transaction':
            valor_limpio = str(nuevo_valor or '').strip()[:20]

        # Actualización en MaterialInspec
        filas_afectadas = MaterialInspec.objects.filter(pk=material_id).update(
            **{nombre_campo_modelo: valor_limpio}
        )

        # Si no encontró en MaterialInspec por PK directa, buscar si el ID recibido era de HistRecibos
        if filas_afectadas == 0:
            hist_rec = HistRecibos.objects.filter(pk=material_id).first()
            if hist_rec:
                # Sincronizar en MaterialInspec asociado
                mat_asoc = MaterialInspec.objects.filter(Item=hist_rec.item, qty=int(hist_rec.quantity or 0)).first()
                if mat_asoc:
                    filas_afectadas = MaterialInspec.objects.filter(pk=mat_asoc.id).update(
                        **{nombre_campo_modelo: valor_limpio}
                    )

                # Si es un campo compatible en HistRecibos (supplier, quantity, transaction)
                if nombre_campo_modelo == 'Supplier':
                    HistRecibos.objects.filter(pk=material_id).update(supplier=valor_limpio)
                elif nombre_campo_modelo == 's_transaction':
                    HistRecibos.objects.filter(pk=material_id).update(transaction=valor_limpio)
                elif nombre_campo_modelo == 'qty':
                    HistRecibos.objects.filter(pk=material_id).update(quantity=float(valor_limpio or 0))

        if filas_afectadas == 0:
            return JsonResponse({
                'status': 'error',
                'mensaje': f'No se encontró el registro con ID {material_id}.'
            }, status=404)

        return JsonResponse({
            'status': 'success',
            'mensaje': f"Campo '{campo}' actualizado a '{valor_limpio}' correctamente.",
            'id': int(material_id),
            'campo': campo,
            'valor': valor_limpio,
            'prioridad_texto': 'URGENTE' if valor_limpio == 1 else 'NORMAL' if nombre_campo_modelo == 'Prioridad' else None,
            'tipo_texto': '10 - Reynosa' if valor_limpio == 10 else '20 - Embraco Mty' if nombre_campo_modelo == 'tipo' else None
        })

    except json.JSONDecodeError:
        return JsonResponse({
            'status': 'error',
            'mensaje': 'Cuerpo de solicitud JSON malformado.'
        }, status=400)
    except Exception as e:
        return JsonResponse({
            'status': 'error',
            'mensaje': f'Error interno en el servidor: {str(e)}'
        }, status=500)
