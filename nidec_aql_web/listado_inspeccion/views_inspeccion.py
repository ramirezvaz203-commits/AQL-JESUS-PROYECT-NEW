import os
from datetime import datetime

from django.conf import settings
from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.contrib.admin.models import LogEntry, ADDITION
from django.contrib.contenttypes.models import ContentType
from main.decorators import permiso_modulo_requerido
from django.http import JsonResponse, FileResponse, Http404
from django.shortcuts import render, get_object_or_404, redirect
from django.urls import reverse
from django.views.decorators.clickjacking import xframe_options_sameorigin

from listado_inspeccion.models import (
    MaterialInspec,
    tblrec_catalogonp,
    tblrec_partprov,
    tblrec_caracteristicas,
)
from listado_inspeccion.utils import obtener_muestra_aql, buscar_archivo_dibujo
from listado_inspeccion.views_impresion import enviar_etiqueta_zebra, imprimir_etiqueta_ajax
from reportes.models import RegistroInspeccion


@login_required(login_url='main:login')
@permiso_modulo_requerido('acceso_listado')
def inspeccion_view(request, id_principal):
    """
    Renderiza la estación principal de inspección física AQL C=0.
    Recupera el material asignado, calcula muestras estadísticas según tablas militares
    y carga la matriz de características normalizadas del número de parte.
    """
    # 1. Recuperar la información base del ítem desde tblrec_materialinspeccion
    registro_base = MaterialInspec.objects.filter(id=id_principal).first()
    if not registro_base:
        messages.error(request, f"No se encontró el registro de material #{id_principal}.")
        return redirect('listado_inspeccion:prioridades')

    num_parte = (registro_base.Item or "Desconocido").strip()
    proveedor_actual = (registro_base.Supplier or "N/A").strip()

    # 2. Obtener la cantidad confirmada previamente por el auditor en sesión o en la base
    items_sesion = request.session.get('items_auditados', {})
    datos_temporales = items_sesion.get(str(id_principal), {})
    cantidad_lote_raw = datos_temporales.get('SubT_Car', registro_base.qty or 0)
    try:
        cantidad_lote_confirmada = int(float(cantidad_lote_raw))
    except (ValueError, TypeError):
        cantidad_lote_confirmada = 0

    # 3. Consultar datos de Catálogo normalizado (tblrec_catalogonp)
    catalogo = tblrec_catalogonp.objects.filter(num_parte=num_parte).first()
    componente = catalogo.descripcion if (catalogo and catalogo.descripcion) else "N/A"

    # 4. Consultar datos de Proveedor, AQL y Skip Lot (tblrec_partprov)
    partprov = tblrec_partprov.objects.filter(num_parte=num_parte, proveedor=proveedor_actual).first()
    if not partprov:
        partprov = tblrec_partprov.objects.filter(num_parte=num_parte, proveedor__iexact=proveedor_actual).first()
    if not partprov:
        partprov = tblrec_partprov.objects.filter(num_parte=num_parte, proveedor__icontains=proveedor_actual).first()
    if not partprov:
        partprov = tblrec_partprov.objects.filter(num_parte=num_parte).first()

    if not partprov or partprov.aql_actual_medible is None or partprov.aql_actual_visual is None:
        messages.error(
            request, 
            f"No se ha encontrado configuración de AQL para el Número de Parte '{num_parte}' y Proveedor '{proveedor_actual}'. "
            f"Por favor configure las reglas de calidad en Administración de Números de Parte."
        )
        return redirect('adm_numeros:adm_num_parte')

    aql_medible_nivel = partprov.aql_actual_medible
    aql_visual_nivel = partprov.aql_actual_visual

    # 5. Cálculos AQL C=0
    muestra_medible = obtener_muestra_aql(cantidad_lote_confirmada, aql_medible_nivel)
    muestra_visual = obtener_muestra_aql(cantidad_lote_confirmada, aql_visual_nivel)

    # 6. Obtener características normalizadas del Número de Parte (tblrec_caracteristicas)
    caracteristicas_lista = tblrec_caracteristicas.objects.filter(num_parte=num_parte).order_by('id_caracteristica')

    # 7. Recuperar estado de sesión si la inspección ya estaba en proceso o concluida
    inspecciones_proceso = request.session.get('inspecciones_proceso', {})
    str_id = str(id_principal)
    datos_proceso = inspecciones_proceso.get(str_id, {})

    malos_medibles_previos = datos_proceso.get('malos_medibles', 0)
    malos_visuales_previos = datos_proceso.get('malos_visuales', 0)
    caracteristicas_evaluadas = [str(x) for x in datos_proceso.get('caracteristicas_evaluadas', [])]
    dictamen_concluido = datos_proceso.get('dictamen_concluido', False)

    dictamen_previo = None
    if dictamen_concluido:
        dictamen_previo = {
            'concluido': True,
            'veredicto': datos_proceso.get('veredicto', 'ACEPTADO'),
            'malos_medibles': malos_medibles_previos,
            'malos_visuales': malos_visuales_previos,
            'total_defectos': datos_proceso.get('total_defectos', malos_medibles_previos + malos_visuales_previos),
            'lote': datos_proceso.get('lote', ''),
            'uom': datos_proceso.get('uom', '')
        }

    # 8. Preparar contexto para la plantilla
    context = {
        'id_principal': id_principal,
        'auditor': request.user.username if request.user.is_authenticated else 'Auditor',
        'num_parte': num_parte,
        'componente': componente,
        'descripcion': componente,
        'cantidad_lote': cantidad_lote_confirmada,
        'fecha_inspeccion': datetime.now().strftime("%m/%d/%Y"),
        'proveedor': partprov.proveedor if partprov else proveedor_actual,
        
        # Datos AQL y Muestreo
        'aql_medible': aql_medible_nivel,
        'aql_visual': aql_visual_nivel,
        'muestra_medible': muestra_medible,
        'muestra_visual': muestra_visual,
        
        # Matriz de características
        'caracteristicas': caracteristicas_lista,
        
        # Contadores de defectos y persistencia ante recarga (F5)
        'malos_medibles': malos_medibles_previos,
        'malos_visuales': malos_visuales_previos,
        'lote_guardado': datos_proceso.get('lote', ''),
        'uom_guardado': datos_proceso.get('uom', ''),
        'caracteristicas_evaluadas': caracteristicas_evaluadas,
        'dictamen_previo': dictamen_previo
    }
    
    return render(request, 'listado_inspeccion/inspeccion.html', context)


def evaluar_medicion_ajax(request):
    """
    Recibe la medición vía AJAX, evalúa si es medible o visual,
    compara contra tolerancias y actualiza los contadores en la sesión.
    """
    if request.method != 'POST':
        return JsonResponse({'status': 'error', 'message': 'Método no permitido'}, status=405)

    caracteristica_id = request.POST.get('caracteristica_id')
    valor_capturado = request.POST.get('valor_capturado')  # Lectura del auditor o 'bueno'/'malo'
    id_principal = request.POST.get('id_principal')

    if not caracteristica_id or not str(caracteristica_id).isdigit():
        return JsonResponse({'status': 'error', 'message': 'ID de característica inválido o no proporcionado.'}, status=400)

    # 1. Obtener la característica de la base de datos normalizada
    carac = get_object_or_404(tblrec_caracteristicas, pk=caracteristica_id)

    # 2. Identificar si es MEDIBLE o VISUAL
    es_medible = (carac.categoria or '').strip().upper() == 'MEDIBLE'
    resultado = "aceptada"

    if es_medible:
        try:
            val = float(valor_capturado)
            limite_min = -abs(float(carac.menos)) if carac.menos is not None else 0.0
            limite_max = abs(float(carac.mas)) if carac.mas is not None else 0.0
            
            # Validación: valor dentro de la tolerancia [min, max]
            if not (limite_min <= val <= limite_max):
                resultado = "rechazada"
        except (ValueError, TypeError):
            resultado = "rechazada"
    else:
        # Característica VISUAL ('bueno' o 'malo')
        if str(valor_capturado).strip().lower() == 'malo':
            resultado = "rechazada"

    # 3. Actualizar contadores de componentes malos en la sesión temporal
    if 'inspecciones_proceso' not in request.session:
        request.session['inspecciones_proceso'] = {}
    
    str_id = str(id_principal)
    if str_id not in request.session['inspecciones_proceso']:
        request.session['inspecciones_proceso'][str_id] = {
            'malos_medibles': 0,
            'malos_visuales': 0
        }

    if resultado == "rechazada":
        if es_medible:
            request.session['inspecciones_proceso'][str_id]['malos_medibles'] += 1
        else:
            request.session['inspecciones_proceso'][str_id]['malos_visuales'] += 1
        
        request.session.modified = True

    return JsonResponse({
        'status': 'success',
        'categoria': 'MEDIBLE' if es_medible else 'VISUAL',
        'resultado': resultado,
        'malos_medibles': request.session['inspecciones_proceso'][str_id]['malos_medibles'],
        'malos_visuales': request.session['inspecciones_proceso'][str_id]['malos_visuales']
    })


@xframe_options_sameorigin
def panel_medicion_frame_view(request):
    """
    Renderiza el iframe para capturar lecturas numéricas.
    Extrae los parámetros enviados por JS desde la URL.
    """
    context = {
        'id_caract': request.GET.get('id_caract', ''),
        'id_principal': request.GET.get('id_principal', ''),
        'nombre': request.GET.get('nombre', '---'),
        'min': request.GET.get('min', '0'),
        'max': request.GET.get('max', '0'),
        'muestra': request.GET.get('muestra', '1')
    }
    return render(request, 'listado_inspeccion/mediciones.html', context)


@xframe_options_sameorigin
def panel_visual_frame_view(request):
    """
    Renderiza el iframe para capturar verificación visual GO / NO GO.
    """
    context = {
        'id_caract': request.GET.get('id_caract', ''),
        'id_principal': request.GET.get('id_principal', ''),
        'nombre': request.GET.get('nombre', '---'),
        'muestra': request.GET.get('muestra', '1')
    }
    return render(request, 'listado_inspeccion/visuales.html', context)


def registrar_caracteristica_ajax(request):
    """
    Registra en sesión que una característica fue evaluada con éxito,
    junto con el No. de Lote y UOM capturados por el auditor,
    para persistir el avance si se recarga la pantalla.
    """
    if request.method != 'POST':
        return JsonResponse({'status': 'error', 'message': 'Método no permitido'}, status=405)

    id_principal = request.POST.get('id_principal')
    caracteristica_id = request.POST.get('caracteristica_id')
    lote = request.POST.get('lote', '').strip()
    uom = request.POST.get('uom', '').strip()

    if not id_principal:
        return JsonResponse({'status': 'error', 'message': 'ID principal requerido'}, status=400)

    session = getattr(request, 'session', None)
    if not session:
        return JsonResponse({'status': 'error', 'message': 'Sesión no disponible'}, status=500)

    if 'inspecciones_proceso' not in session:
        session['inspecciones_proceso'] = {}

    str_id = str(id_principal)
    if str_id not in session['inspecciones_proceso']:
        session['inspecciones_proceso'][str_id] = {
            'malos_medibles': 0,
            'malos_visuales': 0,
            'caracteristicas_evaluadas': []
        }

    datos = session['inspecciones_proceso'][str_id]
    evaluadas = datos.setdefault('caracteristicas_evaluadas', [])
    if caracteristica_id and str(caracteristica_id) not in [str(x) for x in evaluadas]:
        evaluadas.append(str(caracteristica_id))

    if lote:
        datos['lote'] = lote
    if uom:
        datos['uom'] = uom

    session.modified = True
    return JsonResponse({'status': 'success', 'evaluadas': evaluadas})


def reiniciar_inspeccion_ajax(request):
    """
    Descarta la inspección en curso y borra los defectos y lecturas
    guardadas en la sesión para reiniciar el proceso limpiamente a 0.
    """
    if request.method != 'POST':
        return JsonResponse({'status': 'error', 'message': 'Método no permitido'}, status=405)

    id_principal = request.POST.get('id_principal')
    if not id_principal:
        return JsonResponse({'status': 'error', 'message': 'ID principal requerido'}, status=400)

    session = getattr(request, 'session', None)
    if session and 'inspecciones_proceso' in session:
        str_id = str(id_principal)
        if str_id in session['inspecciones_proceso']:
            del session['inspecciones_proceso'][str_id]
            session.modified = True

    return JsonResponse({'status': 'success', 'message': 'Inspección reiniciada correctamente a 0 defectos.'})


def dictamen_final_ajax(request):
    """
    Evalúa el total de componentes malos en la sesión y emite el veredicto definitivo del lote (C=0).
    Registra el estado concluido en sesión para prevenir conteos dobles o pérdida al recargar.
    """
    if request.method != 'POST':
        return JsonResponse({'status': 'error', 'message': 'Método no permitido'}, status=405)

    id_principal = request.POST.get('id_principal')
    lote = request.POST.get('lote', '').strip()
    uom = request.POST.get('uom', '').strip()

    inspecciones = request.session.get('inspecciones_proceso', {})
    str_id = str(id_principal)
    if str_id not in inspecciones:
        inspecciones[str_id] = {
            'malos_medibles': 0,
            'malos_visuales': 0,
            'caracteristicas_evaluadas': []
        }

    datos_lote = inspecciones[str_id]
    malos_med = datos_lote.get('malos_medibles', 0)
    malos_vis = datos_lote.get('malos_visuales', 0)
    total_malos = malos_med + malos_vis
    
    # REGLA DE NEGOCIO C=0: 1 defecto o más = RECHAZADO
    estado = "RECHAZADO" if total_malos > 0 else "ACEPTADO"
    
    # Persistir candado de dictamen final en sesión
    datos_lote['dictamen_concluido'] = True
    datos_lote['veredicto'] = estado
    datos_lote['total_defectos'] = total_malos
    if lote:
        datos_lote['lote'] = lote
    if uom:
        datos_lote['uom'] = uom

    request.session['inspecciones_proceso'] = inspecciones
    request.session.modified = True
    
    return JsonResponse({
        'status': 'success', 
        'veredicto': estado, 
        'total_defectos': total_malos,
        'malos_medibles': malos_med,
        'malos_visuales': malos_vis,
        'lote': datos_lote.get('lote', ''),
        'uom': datos_lote.get('uom', '')
    })


def parse_int_or_none(val):
    """
    Convierte una cadena a entero seguro extrayendo dígitos o retorna None.
    Evita errores de tipo en columnas MySQL int(11) cuando se recibe cadena vacía.
    """
    if val is None:
        return None
    val_str = str(val).strip()
    if not val_str:
        return None
    digits = ''.join(c for c in val_str if c.isdigit())
    if digits:
        try:
            return int(digits)
        except (ValueError, TypeError):
            return None
    return None


def guardar_cierre_lote_ajax(request):
    """
    Guarda el veredicto final en tblrec_registros y limpia la memoria temporal
    para que desaparezca del módulo de prioridades asignadas.
    """
    if request.method != 'POST':
        return JsonResponse({'status': 'error', 'message': 'Método no permitido'}, status=405)

    id_principal = request.POST.get('id_principal')
    lote = request.POST.get('lote')
    estado = request.POST.get('estado')  # ACEPTADO o RECHAZADO
    num_or = request.POST.get('num_or', '')
    num_scar = request.POST.get('num_scar', '')
    num_desviacion = request.POST.get('num_desviacion', '')
    comentarios = request.POST.get('comentarios', '').strip()

    registro_base = MaterialInspec.objects.filter(pk=id_principal).first()
    proveedor_item = (registro_base.Supplier or "N/A").strip() if registro_base else 'N/A'
    numero_parte_inspeccionado = (registro_base.Item or 'Desconocido').strip() if registro_base else 'Desconocido'

    # Consultar datos del catálogo normalizado
    catalogo = tblrec_catalogonp.objects.filter(num_parte=numero_parte_inspeccionado).first()
    componente_item = catalogo.descripcion if (catalogo and catalogo.descripcion) else 'N/A'

    # Verificar si el proveedor tiene Skip Lot habilitado
    partprov = tblrec_partprov.objects.filter(num_parte=numero_parte_inspeccionado, proveedor=proveedor_item).first()
    if not partprov:
        partprov = tblrec_partprov.objects.filter(num_parte=numero_parte_inspeccionado, proveedor__iexact=proveedor_item).first()
    if not partprov:
        partprov = tblrec_partprov.objects.filter(num_parte=numero_parte_inspeccionado).first()

    if comentarios:
        descripcion_final = comentarios[:50]
    else:
        descripcion_final = "SKIPLOT" if (partprov and partprov.skiplot_habilitado) else ""

    # Identificar inspector en turno
    user = getattr(request, 'user', None)
    session = getattr(request, 'session', None)
    if user and getattr(user, 'is_authenticated', False):
        inspector_nombre = user.username
    elif session and hasattr(session, 'get') and session.get('usuario_autenticado'):
        inspector_nombre = session.get('usuario_autenticado')
    else:
        inspector_nombre = 'Auditor'

    # Insertar en tblrec_registros con campos numéricos sanitizados
    try:
        nuevo_registro = RegistroInspeccion.objects.create(
            fecha=datetime.now().strftime('%Y-%m-%d'),
            hora_inspeccion=datetime.now().strftime('%H:%M:%S'),
            num_or=parse_int_or_none(num_or),
            num_desviacion=parse_int_or_none(num_desviacion),
            num_scar=parse_int_or_none(num_scar),
            descripcion=descripcion_final[:50],
            inspector=inspector_nombre[:50],
            lote=str(parse_int_or_none(lote) or lote or '0')[:50],
            proveedor=proveedor_item[:50],
            componente=componente_item[:255],
            estado=(estado or 'ACEPTADO')[:50],
            num_parte=numero_parte_inspeccionado[:255]
        )

        # Trazabilidad nativa en django_admin_log
        if user and getattr(user, 'is_authenticated', False):
            try:
                change_log_msg = f"Inspección concluida. Dictamen: {nuevo_registro.estado}. Auditor NMC: {inspector_nombre}."
                if comentarios:
                    change_log_msg += f" Motivo/Comentarios: {comentarios}"

                ct = ContentType.objects.get_for_model(nuevo_registro)
                LogEntry.objects.log_action(
                    user_id=user.id,
                    content_type_id=ct.pk,
                    object_id=str(nuevo_registro.pk),
                    object_repr=f"Lote {nuevo_registro.lote} (Parte {nuevo_registro.num_parte})",
                    action_flag=ADDITION,
                    change_message=change_log_msg
                )
            except Exception:
                pass
    except Exception as e:
        return JsonResponse({
            'status': 'error',
            'message': f'Error al guardar en base de datos: {str(e)}'
        }, status=500)

    # Eliminar de las estructuras de sesión temporal
    if session and hasattr(session, '__contains__'):
        if 'items_auditados' in session and str(id_principal) in session['items_auditados']:
            del session['items_auditados'][str(id_principal)]
            
        if 'inspecciones_proceso' in session and str(id_principal) in session['inspecciones_proceso']:
            del session['inspecciones_proceso'][str(id_principal)]
            
        session.modified = True

    # Eliminar de tblrec_materialinspeccion para que desaparezca definitivamente de la cola de listado
    if registro_base:
        registro_base.delete()
    elif id_principal:
        MaterialInspec.objects.filter(pk=id_principal).delete()

    url_nueva_pagina = reverse('reportes:listado')

    return JsonResponse({'status': 'success', 'url_redireccion': url_nueva_pagina})


def buscar_dibujo_ajax(request):
    """
    Busca si existe el dibujo PDF según el número de parte y retorna la URL para abrirlo.
    """
    num_parte = request.GET.get('num_parte', '').strip()
    if not num_parte:
        return JsonResponse({'status': 'error', 'message': 'No se pudo identificar el número de parte.'})

    ruta_dibujos = getattr(settings, 'RUTA_DIBUJOS', '')

    if ruta_dibujos and ruta_dibujos.startswith(('http://', 'https://')):
        url_destino = f"{ruta_dibujos.rstrip('/')}/{num_parte}.pdf"
        return JsonResponse({'status': 'success', 'url': url_destino})

    archivo_relativo = buscar_archivo_dibujo(num_parte, ruta_dibujos)

    if archivo_relativo:
        archivo_url = archivo_relativo.replace('\\', '/')
        url_pdf = reverse('listado_inspeccion:ver_dibujo') + f"?archivo={archivo_url}"
        return JsonResponse({'status': 'success', 'url': url_pdf, 'archivo': archivo_relativo})
    else:
        return JsonResponse({'status': 'error', 'message': f'No se encontró plano técnico para el número de parte {num_parte}.'})


def ver_dibujo_pdf_view(request):
    """
    Sirve el archivo PDF encontrado de forma segura para abrirlo en el navegador.
    """
    rel_archivo = request.GET.get('archivo', '').strip()
    if not rel_archivo:
        raise Http404("Archivo no especificado")

    ruta_dibujos = getattr(settings, 'RUTA_DIBUJOS', '')
    if not ruta_dibujos or not os.path.exists(ruta_dibujos):
        raise Http404("La ruta de dibujos no está configurada o no es accesible")

    ruta_absoluta = os.path.abspath(os.path.join(ruta_dibujos, rel_archivo))
    ruta_base_abs = os.path.abspath(ruta_dibujos)

    # Protección contra Directory Traversal
    if not ruta_absoluta.startswith(ruta_base_abs) or not os.path.exists(ruta_absoluta):
        raise Http404("Archivo de dibujo no encontrado")

    try:
        response = FileResponse(open(ruta_absoluta, 'rb'), content_type='application/pdf')
        response['Content-Disposition'] = f'inline; filename="{os.path.basename(ruta_absoluta)}"'
        return response
    except Exception as e:
        raise Http404(f"Error al abrir el archivo de dibujo: {e}")

