"""
=============================================================================
VISTAS: RECEPCIÓN Y GESTIÓN DE IMPORTACIONES DE ALMACÉN - NIDEC AQL
Carga masiva de archivos Excel, respaldo histórico (HistRecibos),
inyección operativa (MaterialInspec), definición de prioridad/tipo y edición AJAX.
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
from django.contrib.auth.decorators import login_required
from main.decorators import permiso_modulo_requerido
from django.db import transaction, models
from django.utils import timezone

from recepcion.models import HistRecibos
from listado_inspeccion.models import MaterialInspec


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
# VISTA PRINCIPAL: PANEL DE GESTIÓN DE IMPORTACIONES
# -----------------------------------------------------------------------------

@login_required(login_url='main:login')
@permiso_modulo_requerido('acceso_recepcion')
@ensure_csrf_cookie
def panel_recepcion_view(request):
    """
    Muestra el panel de recepción de almacén:
    - GET: Renderiza el formulario de carga con filtros avanzados y tabla interactiva.
    - POST: Procesa el archivo Excel con pandas, asigna la prioridad y tipo definidos por el usuario,
            guarda el respaldo en HistRecibos e inyecta los datos operativos en MaterialInspec.
    """
    if request.method == 'POST':
        archivo = request.FILES.get('archivo_excel')

        if not archivo:
            messages.error(request, "Por favor seleccione un archivo Excel (.xlsx o .xls) para importar.")
            return redirect('recepcion:panel')

        if not (archivo.name.endswith('.xlsx') or archivo.name.endswith('.xls')):
            messages.error(request, "Formato no válido. Debe subir un archivo con extensión .xlsx o .xls.")
            return redirect('recepcion:panel')

        # Capturar Prioridad y Tipo (Planta) seleccionados por el usuario antes de inyectar en BD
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
                        Prioridad=prioridad_carga,
                        UOm=uom_val,
                        s_transaction=trans_val,
                        tipo=tipo_carga,
                        fecha=fecha_dt
                    ))
                    ids_creados.append(next_id)

                MaterialInspec.objects.bulk_create(material_objs)

            # Guardamos en la sesión los IDs recién importados para resaltarlos en la interfaz
            request.session['ultimos_ids_importados'] = ids_creados
            request.session.modified = True

            planta_nombre = "10 - Nidec Reynosa" if tipo_carga == 10 else "20 - Embraco Monterrey"
            prioridad_nombre = "URGENTE" if prioridad_carga == 1 else "NORMAL"

            messages.success(
                request,
                f"¡Importación completada con éxito! Se cargaron {len(material_objs)} registros con Planta '{planta_nombre}' "
                f"y Prioridad '{prioridad_nombre}' al módulo de inspección."
            )
            return redirect('recepcion:panel')

        except Exception as e:
            messages.error(request, f"Error durante el procesamiento del archivo Excel: {str(e)}")
            return redirect('recepcion:panel')

    # -------------------------------------------------------------------------
    # Manejo de GET: Filtros específicos (Item, Fecha, Proveedor, Transaction, Prioridad, Tipo)
    # -------------------------------------------------------------------------
    f_item = request.GET.get('item', '').strip()
    f_fecha = request.GET.get('fecha', '').strip()
    f_proveedor = request.GET.get('proveedor', '').strip()
    f_transaction = request.GET.get('transaction', '').strip()
    f_prioridad = request.GET.get('prioridad', '').strip()
    f_tipo = request.GET.get('tipo', '').strip()
    f_recientes = request.GET.get('recientes', '').strip()
    busqueda_general = request.GET.get('q', '').strip()

    registros_qs = MaterialInspec.objects.all().order_by('-id')

    ultimos_ids = request.session.get('ultimos_ids_importados', [])

    # Filtro: Solo recién importados
    if f_recientes == '1' and ultimos_ids:
        registros_qs = registros_qs.filter(id__in=ultimos_ids)

    # Filtro 1: Item (Número de Parte)
    if f_item:
        registros_qs = registros_qs.filter(Item__icontains=f_item)

    # Filtro 2: Fecha (DateT o fecha)
    if f_fecha:
        try:
            f_fecha_date = datetime.strptime(f_fecha, '%Y-%m-%d').date()
            registros_qs = registros_qs.filter(
                models.Q(DateT__date=f_fecha_date) | models.Q(fecha__date=f_fecha_date)
            )
        except (ValueError, TypeError):
            pass

    # Filtro 3: Proveedor
    if f_proveedor:
        registros_qs = registros_qs.filter(Supplier__icontains=f_proveedor)

    # Filtro 4: Transaction (STransaction)
    if f_transaction:
        registros_qs = registros_qs.filter(s_transaction__icontains=f_transaction)

    # Filtro 5: Prioridad (1 = Urgente, 2 = Normal)
    if f_prioridad in ['1', '2']:
        registros_qs = registros_qs.filter(Prioridad=int(f_prioridad))

    # Filtro 6: Tipo de Planta (10 = Reynosa, 20 = Embraco Monterrey)
    if f_tipo in ['10', '20']:
        registros_qs = registros_qs.filter(tipo=int(f_tipo))

    # Compatibilidad: Búsqueda libre
    if busqueda_general:
        registros_qs = registros_qs.filter(
            models.Q(Item__icontains=busqueda_general) | 
            models.Q(Supplier__icontains=busqueda_general) |
            models.Q(s_transaction__icontains=busqueda_general)
        )

    # Métricas para las tarjetas de información superior
    total_registros = MaterialInspec.objects.count()
    total_urgentes = MaterialInspec.objects.filter(Prioridad=1).count()
    total_normales = MaterialInspec.objects.filter(Prioridad=2).count()
    total_reynosa = MaterialInspec.objects.filter(tipo=10).count()
    total_embraco = MaterialInspec.objects.filter(tipo=20).count()

    # Listados únicos para sugerencias en filtros
    proveedores_sugeridos = list(
        MaterialInspec.objects.exclude(Supplier__isnull=True).exclude(Supplier='')
        .values_list('Supplier', flat=True).distinct()[:35]
    )
    transacciones_sugeridas = list(
        MaterialInspec.objects.exclude(s_transaction__isnull=True).exclude(s_transaction='')
        .values_list('s_transaction', flat=True).distinct()[:15]
    )

    hay_filtros_activos = bool(
        f_item or f_fecha or f_proveedor or f_transaction or f_prioridad or f_tipo or f_recientes or busqueda_general
    )

    # Planta por defecto según el perfil del usuario autenticado (Reynosa=10, Monterrey=20)
    planta_usuario = 10
    if request.user.is_authenticated:
        perfil = getattr(request.user, 'perfil', None)
        if perfil:
            planta_usuario = perfil.planta

    # Limitamos la consulta a los primeros 200 registros filtrados para máxima fluidez
    registros = list(registros_qs[:200])

    context = {
        'registros': registros,
        'total_registros': total_registros,
        'total_urgentes': total_urgentes,
        'total_normales': total_normales,
        'total_reynosa': total_reynosa,
        'total_embraco': total_embraco,
        'planta_usuario': planta_usuario,
        'f_item': f_item,
        'f_fecha': f_fecha,
        'f_proveedor': f_proveedor,
        'f_transaction': f_transaction,
        'f_prioridad': f_prioridad,
        'f_tipo': f_tipo,
        'f_recientes': f_recientes,
        'busqueda_general': busqueda_general,
        'hay_filtros_activos': hay_filtros_activos,
        'ultimos_ids': ultimos_ids,
        'conteo_mostrados': len(registros),
        'proveedores_sugeridos': proveedores_sugeridos,
        'transacciones_sugeridas': transacciones_sugeridas,
    }

    return render(request, 'recepcion/panel_recepcion.html', context)


# -----------------------------------------------------------------------------
# API AJAX: ACTUALIZACIÓN INLINE EN TIEMPO REAL
# -----------------------------------------------------------------------------

@require_http_methods(["POST"])
def api_actualizar_material(request):
    """
    Recibe peticiones AJAX (fetch) para actualizar en tiempo real un campo
    específico (Prioridad, tipo, qty, Supplier, s_transaction) de un registro en MaterialInspec.
    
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

        # Mapeo de campos permitidos y sus nombres en el modelo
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
