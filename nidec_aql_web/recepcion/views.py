"""
=============================================================================
VISTAS: RECEPCIÓN Y GESTIÓN DE IMPORTACIONES DE ALMACÉN - NIDEC AQL
Carga masiva de archivos Excel, respaldo histórico (HistRecibos),
inyección operativa (MaterialInspec), definición de prioridad/tipo por fila del archivo,
trazabilidad de estado (Cargado para inspección / Inspeccionado Aprobado / Rechazado),
paginación avanzada y exportación a Excel (.xlsx).
=============================================================================
"""

import json
from datetime import datetime
import pandas as pd

from django.shortcuts import render, redirect
from django.http import JsonResponse, HttpResponse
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
from listado_inspeccion.models import MaterialInspec, ColaInspeccion
from reportes.models import RegistroInspeccion
from nidec_aql_web.timezone_utils import ahora_local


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
        self.packing_slip = hist.packing_slip or ''
        self.bill_of_lading = hist.bill_of_lading or ''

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


def construir_queryset_hist_recibos(params=None, request=None):
    """
    Construye el QuerySet base de HistRecibos aplicando todos los filtros
    que pueden resolverse directamente a nivel SQL.
    """
    if params is None:
        params = {}

    f_item = params.get('item', '').strip()
    f_fecha = params.get('fecha', '').strip()
    f_proveedor = params.get('proveedor', '').strip()
    f_transaction = params.get('transaction', '').strip()
    f_recientes = params.get('recientes', '').strip()
    f_packing_slip = params.get('packing_slip', '').strip()
    f_bill_of_lading = params.get('bill_of_lading', '').strip()
    busqueda_general = params.get('q', '').strip()

    hist_qs = HistRecibos.objects.all().order_by('-id_material')

    ultimos_ids = []
    if request and hasattr(request, 'session'):
        ultimos_ids = request.session.get('ultimos_ids_importados', [])
        if f_recientes == '1' and ultimos_ids:
            hist_qs = hist_qs.filter(id_material__in=ultimos_ids)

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
            Q(transaction__icontains=busqueda_general) |
            Q(packing_slip__icontains=busqueda_general) |
            Q(bill_of_lading__icontains=busqueda_general)
        )

    if f_packing_slip:
        hist_qs = hist_qs.filter(packing_slip__icontains=f_packing_slip)

    if f_bill_of_lading:
        hist_qs = hist_qs.filter(bill_of_lading__icontains=f_bill_of_lading)    

    return hist_qs, ultimos_ids


def decorar_lote_hist_recibos(hists_lista, hist_qs_base=None):
    """
    Enriquece únicamente el subconjunto de registros de HistRecibos recibido
    cruzando contra MaterialInspec y RegistroInspeccion en bloque (O(página)).
    Si se recibe hist_qs_base y la página no es la primera, descuenta los
    emparejamientos consumidos por registros más recientes.
    """
    if not hists_lista:
        return []

    items_unicos = {
        h.item.strip().upper()
        for h in hists_lista
        if h.item and h.item.strip()
    }

    mats_activos = list(MaterialInspec.objects.filter(Item__in=items_unicos).order_by('-id'))
    mat_por_clave = {}
    for m in mats_activos:
        k = ((m.Item or '').strip().upper(), m.qty)
        mat_por_clave.setdefault(k, []).append(m)

    regs_concluidos = list(RegistroInspeccion.objects.filter(num_parte__in=items_unicos).order_by('-id_registro'))
    reg_por_item = {}
    for r in regs_concluidos:
        k_item = (r.num_parte or '').strip().upper()
        reg_por_item.setdefault(k_item, []).append(r)

    used_mat_ids = set()
    used_reg_ids = set()

    # Si estamos decorando una página intermedia, descontar candidatos consumidos en páginas previas
    if hist_qs_base is not None and hists_lista:
        max_id_pagina = hists_lista[0].id_material
        previos_qs = hist_qs_base.filter(
            id_material__gt=max_id_pagina,
            item__in=items_unicos
        ).values_list('item', 'quantity')

        for prev_item, prev_qty in previos_qs:
            p_item_str = (prev_item or '').strip().upper()
            p_qty_val = int(prev_qty or 0)
            p_key = (p_item_str, p_qty_val)
            matched_prev_mat = False
            if p_key in mat_por_clave:
                for cand in mat_por_clave[p_key]:
                    if cand.id not in used_mat_ids:
                        used_mat_ids.add(cand.id)
                        matched_prev_mat = True
                        break
            if not matched_prev_mat and p_item_str in reg_por_item:
                for cand in reg_por_item[p_item_str]:
                    if cand.id_registro not in used_reg_ids:
                        used_reg_ids.add(cand.id_registro)
                        break

    decorados = []
    for h in hists_lista:
        item_str = (h.item or '').strip().upper()
        qty_val = int(h.quantity or 0)
        key_mat = (item_str, qty_val)

        mat_match = None
        if key_mat in mat_por_clave:
            for candidate in mat_por_clave[key_mat]:
                if candidate.id not in used_mat_ids:
                    mat_match = candidate
                    used_mat_ids.add(candidate.id)
                    break

        reg_match = None
        if not mat_match and item_str in reg_por_item:
            for candidate in reg_por_item[item_str]:
                if candidate.id_registro not in used_reg_ids:
                    reg_match = candidate
                    used_reg_ids.add(candidate.id_registro)
                    break

        if not mat_match and not reg_match and item_str in reg_por_item and reg_por_item[item_str]:
            reg_match = reg_por_item[item_str][0]

        decorados.append(RegistroRecepcionDecorado(h, mat=mat_match, reg=reg_match))

    return decorados


def obtener_registros_recepcion_resueltos(params=None, request=None, max_limit=None):
    """
    Obtiene los registros históricos de recepción (tblrec_histrecibos),
    aplica filtros de búsqueda y resuelve el estado de inspección cruzando
    con tblrec_materialinspeccion y tblrec_registros de forma optimizada.
    """
    if params is None:
        params = {}

    f_prioridad = params.get('prioridad', '').strip()
    f_tipo = params.get('tipo', '').strip()
    f_estado = params.get('estado', '').strip()

    hist_qs, ultimos_ids = construir_queryset_hist_recibos(params, request=request)
    if max_limit:
        hist_qs = hist_qs[:max_limit]

    hists_lista = list(hist_qs)
    todos_decorados = decorar_lote_hist_recibos(hists_lista)

    if not (f_prioridad in ['1', '2'] or f_tipo in ['10', '20'] or f_estado):
        return todos_decorados, ultimos_ids

    f_est_lower = f_estado.lower() if f_estado else ''
    decorados_filtrados = []
    for obj in todos_decorados:
        if f_prioridad in ['1', '2'] and obj.Prioridad != int(f_prioridad):
            continue
        if f_tipo in ['10', '20'] and obj.tipo != int(f_tipo):
            continue
        if f_est_lower:
            if f_est_lower == 'cargado' and obj.estado_codigo != 'cargado':
                continue
            elif f_est_lower == 'aprobado' and obj.estado_codigo != 'aprobado':
                continue
            elif f_est_lower == 'rechazado' and obj.estado_codigo != 'rechazado':
                continue
        decorados_filtrados.append(obj)

    return decorados_filtrados, ultimos_ids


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
            (tanto a nivel general como personalizados por fila), guarda el respaldo en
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

            # Filtrar filas descartadas manualmente por el usuario en la previsualización
            filas_descartadas_raw = request.POST.getlist('filas_descartadas')
            filas_descartadas = set()
            for val in filas_descartadas_raw:
                for parte in str(val).split(','):
                    parte_str = parte.strip()
                    if parte_str.isdigit():
                        filas_descartadas.add(int(parte_str))

            filas_activas = [
                (idx, row)
                for idx, (_, row) in enumerate(df.iterrows())
                if idx not in filas_descartadas
            ]

            if not filas_activas:
                messages.warning(
                    request,
                    "Todas las filas del archivo Excel fueron descartadas. No se importó ningún registro."
                )
                return redirect('recepcion:panel')

            # 3. Guardado en Bloque dentro de una Transacción Atómica
            with transaction.atomic():
                # A) Creación de respaldo en HistRecibos (tblrec_histrecibos)
                hist_objs = []
                for _, row in filas_activas:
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

                for pos_activa, (idx, row) in enumerate(filas_activas, start=1):
                    next_id = max_id + pos_activa
                    fecha_dt = parse_seguro_fecha(row.get(col_date))
                    item_val = parse_seguro_str(row.get(col_item), 25).upper()
                    qty_val = parse_seguro_int(row.get(col_qty))
                    supp_val = parse_seguro_str(row.get(col_supp), 60)
                    uom_val = parse_seguro_str(row.get(col_uom), 20, default='Each')
                    trans_val = parse_seguro_str(row.get(col_trans), 20, default='Receive')

                    # Cada fila se configura de forma independiente, aunque repita el número de parte.
                    prio_post_key = f"prio_fila_{idx}"
                    tipo_post_key = f"tipo_fila_{idx}"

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

            detalle_descartadas = (
                f" ({len(filas_descartadas)} fila(s) descartada(s) omitida(s))."
                if filas_descartadas else "."
            )
            messages.success(
                request,
                f"¡Importación completada con éxito! Se cargaron {len(material_objs)} filas en almacén correspondientes "
                f"a {len(partes_configuradas_conteo)} números de parte distintos con su prioridad y planta asignadas{detalle_descartadas}"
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
    f_packing_slip = request.GET.get('packing_slip', '').strip()
    f_bill_of_lading = request.GET.get('bill_of_lading', '').strip()
    busqueda_general = request.GET.get('q', '').strip()

    # Tamaño de página seleccionable (10, 25, 50, 100)
    per_page_str = request.GET.get('per_page', '25').strip()
    try:
        per_page = int(per_page_str)
        if per_page not in [10, 25, 50, 100]:
            per_page = 25
    except (ValueError, TypeError):
        per_page = 25

    total_registros_global = HistRecibos.objects.count()
    page_number = request.GET.get('page', 1)
    tiene_filtros_en_memoria = bool(f_prioridad in ['1', '2'] or f_tipo in ['10', '20'] or f_estado)

    if not tiene_filtros_en_memoria:
        # Ruta rápida SQL: Paginar directamente en Base de Datos y decorar solo la página visible
        hist_qs, ultimos_ids = construir_queryset_hist_recibos(request.GET, request=request)
        paginator = Paginator(hist_qs, per_page)
        try:
            registros_paginados = paginator.page(page_number)
        except PageNotAnInteger:
            registros_paginados = paginator.page(1)
        except EmptyPage:
            registros_paginados = paginator.page(paginator.num_pages)

        registros_paginados.object_list = decorar_lote_hist_recibos(
            list(registros_paginados.object_list),
            hist_qs_base=hist_qs if registros_paginados.number > 1 else None
        )
        total_filtrados = paginator.count

        # Métricas calculadas por agregación SQL directa sin recorrer toda la tabla en memoria
        mat_qs_stats = MaterialInspec.objects.all()
        if f_item:
            mat_qs_stats = mat_qs_stats.filter(Item__icontains=f_item)
        if f_proveedor:
            mat_qs_stats = mat_qs_stats.filter(Supplier__icontains=f_proveedor)
        if f_transaction:
            mat_qs_stats = mat_qs_stats.filter(s_transaction__icontains=f_transaction)

        mat_aggr = mat_qs_stats.aggregate(
            urgentes=models.Count('id', filter=Q(Prioridad=1)),
            embraco=models.Count('id', filter=Q(tipo=20)),
            total_mat=models.Count('id'),
        )
        total_urgentes = min(mat_aggr['urgentes'] or 0, total_filtrados)
        total_normales = max(0, total_filtrados - total_urgentes)
        total_embraco = min(mat_aggr['embraco'] or 0, total_filtrados)
        total_reynosa = max(0, total_filtrados - total_embraco)
        total_cargados = min(mat_aggr['total_mat'] or 0, total_filtrados)
        total_aprobados = sum(1 for r in registros_paginados.object_list if r.estado_codigo == 'aprobado')
        total_rechazados = sum(1 for r in registros_paginados.object_list if r.estado_codigo == 'rechazado')
    else:
        # Cuando se filtra por Prioridad, Tipo o Estado (atributos resueltos), acotar con límite seguro
        todos_decorados, ultimos_ids = obtener_registros_recepcion_resueltos(
            request.GET, request=request, max_limit=5000
        )
        total_filtrados = len(todos_decorados)

        total_urgentes = sum(1 for r in todos_decorados if r.Prioridad == 1)
        total_normales = sum(1 for r in todos_decorados if r.Prioridad == 2)
        total_reynosa = sum(1 for r in todos_decorados if r.tipo == 10)
        total_embraco = sum(1 for r in todos_decorados if r.tipo == 20)
        total_cargados = sum(1 for r in todos_decorados if r.estado_codigo == 'cargado')
        total_aprobados = sum(1 for r in todos_decorados if r.estado_codigo == 'aprobado')
        total_rechazados = sum(1 for r in todos_decorados if r.estado_codigo == 'rechazado')

        paginator = Paginator(todos_decorados, per_page)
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
        f_item or f_fecha or f_proveedor or f_transaction or f_prioridad or f_tipo or f_estado or f_recientes or f_packing_slip or f_bill_of_lading or busqueda_general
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
        'f_packing_slip': f_packing_slip,
        'f_bill_of_lading': f_bill_of_lading,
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
# API AJAX: PREVISUALIZACIÓN Y CONFIGURACIÓN POR FILA EN ARCHIVO EXCEL
# -----------------------------------------------------------------------------

@require_POST
def api_analizar_archivo_excel(request):
    """
    Endpoint AJAX para previsualizar el archivo Excel antes de importarlo:
    - Detecta cada fila válida del archivo, incluso si repite un número de parte.
    - Permite asignar prioridad y planta de forma independiente para cada fila.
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

        filas_archivo = []
        for indice, (indice_df, row) in enumerate(df.iterrows()):
            proveedor = parse_seguro_str(row.get(col_supp), 60, default='N/A') if col_supp else 'N/A'
            filas_archivo.append({
                'indice': indice,
                'fila_excel': int(indice_df) + 2,
                'item': parse_seguro_str(row.get(col_item), 25).upper(),
                'cantidad': parse_seguro_float(row.get(col_qty)) if col_qty else 0,
                'proveedor': proveedor or 'N/A',
            })

        return JsonResponse({
            'status': 'success',
            'nombre_archivo': archivo.name,
            'total_filas': int(len(df)),
            'total_partes': int(df[col_item].astype(str).str.strip().str.upper().nunique()),
            'filas': filas_archivo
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
    decorados, _ = obtener_registros_recepcion_resueltos(request.GET, request=request, max_limit=10000)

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
    ws.merge_cells("A1:L1")
    ws["A1"] = "NIDEC MOTORES REYNOSA • RECEPCIÓN E IMPORTACIONES DE ALMACÉN"
    ws["A1"].font = font_titulo
    ws["A1"].alignment = align_left

    ws.merge_cells("A2:L2")
    fecha_reporte = ahora_local().strftime("%d/%m/%Y %H:%M")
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
        "PACKING SLIP",
        "BILL OF LADING",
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
            reg.packing_slip,
            reg.bill_of_lading,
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

            if col_idx in [1, 3, 4, 6, 8, 9, 10, 11]:
                cell.alignment = align_center
            elif col_idx == 5:
                cell.alignment = align_right
            else:
                cell.alignment = align_left

            # Resaltado especial de la columna Estado (columna 10)
            if col_idx == 12:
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

    nombre_archivo = f"Recepcion_Materiales_Nidec_{ahora_local().strftime('%Y%m%d_%H%M')}.xlsx"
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
        if str(request.content_type or '').startswith('application/json'):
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
            'packing_slip': 'packing_slip',
            'bill_of_lading': 'bill_of_lading',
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

        elif nombre_campo_modelo == 'packing_slip':
            valor_limpio = str(nuevo_valor or '').strip()[:255]

        elif nombre_campo_modelo == 'bill_of_lading':
            valor_limpio = str(nuevo_valor or '').strip()[:10]

        # Actualización según el modelo al que corresponde el campo
        if nombre_campo_modelo in ['packing_slip', 'bill_of_lading']:
            filas_afectadas = HistRecibos.objects.filter(pk=material_id).update(
                **{nombre_campo_modelo: valor_limpio}
            )
        else:
            # Actualización en MaterialInspec
            filas_afectadas = MaterialInspec.objects.filter(pk=material_id).update(
                **{nombre_campo_modelo: valor_limpio}
            )

        # Si no encontró en MaterialInspec por PK directa, buscar si el ID recibido era de HistRecibos
        if filas_afectadas == 0:
            hist_rec = HistRecibos.objects.filter(pk=material_id).first()
            if hist_rec:
                # Sincronizar en MaterialInspec asociado (comparación insensible a mayúsculas/espacios)
                item_limpio = (hist_rec.item or '').strip()
                mat_asoc = MaterialInspec.objects.filter(
                    Item__iexact=item_limpio,
                    qty=int(hist_rec.quantity or 0)
                ).first()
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


# -----------------------------------------------------------------------------
# API AJAX: ELIMINACIÓN DE LOTE RECIBIDO EN BASE DE DATOS
# -----------------------------------------------------------------------------

@login_required(login_url='main:login')
@permiso_modulo_requerido('acceso_recepcion')
@require_http_methods(["POST", "DELETE"])
def api_eliminar_material(request):
    """
    Elimina un lote recibido tanto de la tabla histórica (HistRecibos / tblrec_histrecibos)
    como de la tabla operativa de inspección (MaterialInspec / tblrec_materialinspeccion)
    y de la cola activa (ColaInspeccion / tblrec_colainspeccion) si existiera.
    """
    try:
        if str(request.content_type or '').startswith('application/json'):
            datos = json.loads(request.body.decode('utf-8'))
        else:
            datos = request.POST

        raw_id = datos.get('id')
        raw_mat_id = datos.get('mat_id')

        hist_id = parse_seguro_int(raw_id, default=None) if raw_id not in [None, ''] else None
        mat_id = parse_seguro_int(raw_mat_id, default=None) if raw_mat_id not in [None, ''] else None

        if not hist_id and not mat_id:
            return JsonResponse({
                'status': 'error',
                'mensaje': 'Falta el identificador del lote a eliminar.'
            }, status=400)

        with transaction.atomic():
            hist_rec = HistRecibos.objects.filter(pk=hist_id).first() if hist_id else None
            mat_rec = MaterialInspec.objects.filter(pk=mat_id).first() if mat_id else None

            # Si no se pasó mat_id o no se halló por PK directa, buscar e iterar en MaterialInspec
            if not mat_rec and hist_rec:
                item_limpio = (hist_rec.item or '').strip()
                qty_entera = int(hist_rec.quantity or 0)
                supp_limpio = (hist_rec.supplier or '').strip().upper()

                candidatos_mat = list(
                    MaterialInspec.objects.filter(
                        Item__iexact=item_limpio,
                        qty=qty_entera
                    ).order_by('-id')
                )
                for cand in candidatos_mat:
                    if (cand.Supplier or '').strip().upper() == supp_limpio:
                        mat_rec = cand
                        break
                if not mat_rec and candidatos_mat:
                    mat_rec = candidatos_mat[0]

            # Respaldo inverso: si el ID enviado correspondía a MaterialInspec
            if not hist_rec and hist_id and not mat_rec:
                mat_rec = MaterialInspec.objects.filter(pk=hist_id).first()

            if not hist_rec and mat_rec:
                item_mat = (mat_rec.Item or '').strip()
                qty_mat = float(mat_rec.qty or 0)
                supp_mat = (mat_rec.Supplier or '').strip().upper()

                candidatos_hist = list(
                    HistRecibos.objects.filter(
                        item__iexact=item_mat,
                        quantity=qty_mat
                    ).order_by('-id_material')
                )
                for cand_h in candidatos_hist:
                    if (cand_h.supplier or '').strip().upper() == supp_mat:
                        hist_rec = cand_h
                        break
                if not hist_rec and candidatos_hist:
                    hist_rec = candidatos_hist[0]

            if not hist_rec and not mat_rec:
                return JsonResponse({
                    'status': 'error',
                    'mensaje': f'No se encontró el lote #{hist_id or mat_id} en la base de datos.'
                }, status=404)

            item_nombre = (
                (hist_rec.item if hist_rec and hist_rec.item else None)
                or (mat_rec.Item if mat_rec and mat_rec.Item else 'N/A')
            )
            id_hist_eliminado = hist_rec.id_material if hist_rec else None
            id_mat_eliminado = mat_rec.id if mat_rec else mat_id

            # 1. Eliminar registros asociados en ColaInspeccion (tblrec_colainspeccion)
            if id_mat_eliminado:
                ColaInspeccion.objects.filter(
                    Q(material_id=id_mat_eliminado) | Q(material_id_orig=id_mat_eliminado)
                ).delete()

            # 2. Eliminar registro operativo en MaterialInspec (tblrec_materialinspeccion)
            if mat_rec:
                mat_rec.delete()

            # 3. Eliminar registro histórico en HistRecibos (tblrec_histrecibos)
            if hist_rec:
                hist_rec.delete()

        # 4. Limpiar referencias en sesión si existían
        if hasattr(request, 'session'):
            modificado_sesion = False
            ultimos_ids = request.session.get('ultimos_ids_importados', [])
            if id_hist_eliminado and id_hist_eliminado in ultimos_ids:
                ultimos_ids = [uid for uid in ultimos_ids if uid != id_hist_eliminado]
                request.session['ultimos_ids_importados'] = ultimos_ids
                modificado_sesion = True

            if id_mat_eliminado:
                str_mat_id = str(id_mat_eliminado)
                items_auditados = request.session.get('items_auditados', {})
                if str_mat_id in items_auditados:
                    items_auditados.pop(str_mat_id, None)
                    request.session['items_auditados'] = items_auditados
                    modificado_sesion = True

                inspecciones_proc = request.session.get('inspecciones_proceso', {})
                if str_mat_id in inspecciones_proc:
                    inspecciones_proc.pop(str_mat_id, None)
                    request.session['inspecciones_proceso'] = inspecciones_proc
                    modificado_sesion = True

            if modificado_sesion:
                request.session.modified = True

        total_restante = HistRecibos.objects.count()

        return JsonResponse({
            'status': 'success',
            'mensaje': f"Lote #{id_hist_eliminado or id_mat_eliminado} ({item_nombre}) eliminado correctamente de la base de datos.",
            'id_eliminado': id_hist_eliminado,
            'mat_id_eliminado': id_mat_eliminado,
            'item': item_nombre,
            'total_registros': total_restante
        })

    except json.JSONDecodeError:
        return JsonResponse({
            'status': 'error',
            'mensaje': 'Cuerpo de solicitud JSON malformado.'
        }, status=400)
    except Exception as e:
        return JsonResponse({
            'status': 'error',
            'mensaje': f'Error al eliminar el lote de la base de datos: {str(e)}'
        }, status=500)

