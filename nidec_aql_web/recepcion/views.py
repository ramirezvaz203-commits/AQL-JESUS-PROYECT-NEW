"""
=============================================================================
VISTAS: RECEPCIÓN Y GESTIÓN DE IMPORTACIONES DE ALMACÉN - NIDEC AQL
Carga masiva de archivos Excel, respaldo histórico (HistRecibos),
inyección operativa (MaterialInspec) y edición en tiempo real (AJAX).
=============================================================================
"""

import json
from datetime import datetime
import pandas as pd

from django.shortcuts import render, redirect
from django.http import JsonResponse, HttpResponseBadRequest
from django.views.decorators.csrf import ensure_csrf_cookie
from django.views.decorators.http import require_http_methods
from django.contrib import messages
from django.db import transaction, models
from django.utils import timezone

from recepcion.models import HistRecibos
from listado.models import MaterialInspec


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
    if pd.isna(val) or val is None or str(val).strip() == "":
        return timezone.now()
    try:
        dt = pd.to_datetime(val, errors='coerce')
        if pd.isna(dt):
            return timezone.now()
        if hasattr(dt, 'to_pydatetime'):
            dt = dt.to_pydatetime()
        if timezone.is_naive(dt):
            dt = timezone.make_aware(dt, timezone.get_current_timezone())
        return dt
    except Exception:
        return timezone.now()


def parse_seguro_int(val, default=0):
    """Convierte cadenas, flotantes con comas o NaN a un entero válido."""
    if pd.isna(val) or val is None:
        return default
    try:
        limpio = str(val).replace(",", "").strip()
        return int(float(limpio))
    except Exception:
        return default


def parse_seguro_float(val, default=0.0):
    """Convierte cadenas con comas o formatos numéricos a float."""
    if pd.isna(val) or val is None:
        return default
    try:
        limpio = str(val).replace(",", "").strip()
        return float(limpio)
    except Exception:
        return default


def parse_seguro_str(val, max_length=255, default=""):
    """Limpia cadenas, recorta espacios y trunca a la longitud máxima del campo."""
    if pd.isna(val) or val is None:
        return default
    texto = str(val).strip()
    return texto[:max_length]


# -----------------------------------------------------------------------------
# VISTA PRINCIPAL: PANEL DE GESTIÓN DE IMPORTACIONES
# -----------------------------------------------------------------------------

@ensure_csrf_cookie
def panel_recepcion_view(request):
    """
    Muestra el panel de recepción de almacén:
    - GET: Renderiza el formulario de carga y la tabla interactiva de materiales.
    - POST: Procesa el archivo Excel con pandas, guarda el respaldo en HistRecibos
            e inyecta los datos operativos en MaterialInspec.
    """
    if request.method == 'POST':
        archivo = request.FILES.get('archivo_excel')

        if not archivo:
            messages.error(request, "Por favor seleccione un archivo Excel (.xlsx o .xls) para importar.")
            return redirect('recepcion:panel')

        if not (archivo.name.endswith('.xlsx') or archivo.name.endswith('.xls')):
            messages.error(request, "Formato no válido. Debe subir un archivo con extensión .xlsx o .xls.")
            return redirect('recepcion:panel')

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
                # Calculamos el siguiente Id_T consecutivo ya que la tabla física no tiene AUTO_INCREMENT
                max_id = MaterialInspec.objects.aggregate(models.Max('id'))['id__max'] or 0
                
                material_objs = []
                ids_creados = []
                for idx, (_, row) in enumerate(df.iterrows()):
                    next_id = max_id + 1 + idx
                    fecha_dt = parse_seguro_fecha(row.get(col_date))
                    item_val = parse_seguro_str(row.get(col_item), 25).upper()
                    qty_val = parse_seguro_int(row.get(col_qty))
                    supp_val = parse_seguro_str(row.get(col_supp), 60)
                    uom_val = parse_seguro_str(row.get(col_uom), 20, default='Each')
                    trans_val = parse_seguro_str(row.get(col_trans), 20, default='Receive')

                    material_objs.append(MaterialInspec(
                        id=next_id,
                        Item=item_val,
                        qty=qty_val,
                        Supplier=supp_val,
                        DateT=fecha_dt,
                        Prioridad=2,  # 2 = NORMAL por defecto (1 = URGENTE)
                        UOm=uom_val,
                        s_transaction=trans_val,
                        tipo=10,
                        fecha=fecha_dt
                    ))
                    ids_creados.append(next_id)

                MaterialInspec.objects.bulk_create(material_objs)

            # Guardamos en la sesión los IDs recién importados para resaltarlos en la interfaz
            request.session['ultimos_ids_importados'] = ids_creados
            request.session.modified = True

            messages.success(
                request,
                f"¡Importación completada con éxito! Se cargaron {len(material_objs)} registros en el módulo "
                f"de inspección y se respaldaron en el histórico."
            )
            return redirect('recepcion:panel')

        except Exception as e:
            messages.error(request, f"Error durante el procesamiento del archivo Excel: {str(e)}")
            return redirect('recepcion:panel')

    # Manejo de GET: Renderizado del panel y la tabla interactiva
    busqueda = request.GET.get('q', '').strip()
    filtro_prioridad = request.GET.get('prioridad', '').strip()
    filtro_recientes = request.GET.get('recientes', '').strip()

    # Base de consulta: registros activos ordenados por ID descendente
    registros_qs = MaterialInspec.objects.all().order_by('-id')

    ultimos_ids = request.session.get('ultimos_ids_importados', [])

    # Filtros opcionales
    if filtro_recientes == '1' and ultimos_ids:
        registros_qs = registros_qs.filter(id__in=ultimos_ids)

    if busqueda:
        registros_qs = registros_qs.filter(
            models.Q(Item__icontains=busqueda) | 
            models.Q(Supplier__icontains=busqueda) |
            models.Q(s_transaction__icontains=busqueda)
        )

    if filtro_prioridad in ['1', '2']:
        registros_qs = registros_qs.filter(Prioridad=int(filtro_prioridad))

    # Métricas para las tarjetas de información superior
    total_registros = MaterialInspec.objects.count()
    total_urgentes = MaterialInspec.objects.filter(Prioridad=1).count()
    total_normales = MaterialInspec.objects.filter(Prioridad=2).count()

    # Limitamos la consulta a los últimos 150 para garantizar máxima fluidez
    registros = list(registros_qs[:150])

    context = {
        'registros': registros,
        'total_registros': total_registros,
        'total_urgentes': total_urgentes,
        'total_normales': total_normales,
        'busqueda': busqueda,
        'filtro_prioridad': filtro_prioridad,
        'filtro_recientes': filtro_recientes,
        'ultimos_ids': ultimos_ids,
        'conteo_mostrados': len(registros),
    }

    return render(request, 'recepcion/panel_recepcion.html', context)


# -----------------------------------------------------------------------------
# API AJAX: ACTUALIZACIÓN INLINE EN TIEMPO REAL
# -----------------------------------------------------------------------------

@require_http_methods(["POST"])
def api_actualizar_material(request):
    """
    Recibe peticiones AJAX (fetch) para actualizar en tiempo real un campo
    específico (Item, qty, Supplier, Prioridad) de un registro en MaterialInspec.
    Las modificaciones impactan de inmediato el listado de inspección de los auditores.
    """
    try:
        # Soporta tanto payload JSON como Form Data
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

        # Mapeo de campos permitidos y sus nombres en el modelo
        campos_permitidos = {
            'Item': 'Item',
            'item': 'Item',
            'qty': 'qty',
            'Quantity': 'qty',
            'Supplier': 'Supplier',
            'supplier': 'Supplier',
            'Prioridad': 'Prioridad',
            'prioridad': 'Prioridad',
            's_transaction': 's_transaction',
            'transaction': 's_transaction',
            'Transaction': 's_transaction',
            'STransaction': 's_transaction',
        }

        if campo not in campos_permitidos:
            return JsonResponse({
                'status': 'error',
                'mensaje': f"El campo '{campo}' no es editable o no existe."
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

        elif nombre_campo_modelo == 'Item':
            valor_limpio = str(nuevo_valor or '').strip().upper()[:25]
            if not valor_limpio:
                return JsonResponse({
                    'status': 'error',
                    'mensaje': 'El código de Item no puede estar vacío.'
                }, status=400)

        elif nombre_campo_modelo == 'Supplier':
            valor_limpio = str(nuevo_valor or '').strip()[:60]

        elif nombre_campo_modelo == 's_transaction':
            valor_limpio = str(nuevo_valor or '').strip()[:20]

        # Actualización atómica en base de datos
        filas_afectadas = MaterialInspec.objects.filter(pk=material_id).update(
            **{nombre_campo_modelo: valor_limpio}
        )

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
            'prioridad_texto': 'URGENTE' if valor_limpio == 1 else 'NORMAL' if nombre_campo_modelo == 'Prioridad' else None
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
