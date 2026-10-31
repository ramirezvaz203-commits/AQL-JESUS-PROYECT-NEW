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

from django.db.models import Q
from listado_inspeccion.models import (
    MaterialInspec,
    ColaInspeccion,
    tblrec_catalogonp,
    tblrec_partprov,
    tblrec_caracteristicas,
)
from listado_inspeccion.utils import (
    obtener_muestra_aql,
    buscar_archivo_dibujo,
    calcular_ppm_y_porcentaje,
    calcular_metricas_rechazo,
)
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

    # 2. Obtener la cantidad confirmada previamente por el auditor en BD (ColaInspeccion) o en sesión
    item_cola = ColaInspeccion.objects.filter(
        Q(material_id=id_principal) | Q(material_id_orig=id_principal),
        estado__in=['PENDIENTE', 'EN_PROCESO']
    ).first()

    if item_cola:
        cantidad_lote_confirmada = item_cola.cantidad_confirmada or (registro_base.qty if registro_base else 0)
        if item_cola.estado == 'PENDIENTE':
            item_cola.estado = 'EN_PROCESO'
            item_cola.save(update_fields=['estado'])
    else:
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

    # 5.1 Evaluación de Skip-Lot (ISO 2859-3)
    resultado_skiplot = None
    if partprov and partprov.skip_lot_habilitado:
        from adm_numeros.services_skiplot import evaluar_lote_skiplot
        resultado_skiplot = evaluar_lote_skiplot(partprov, cantidad_lote=cantidad_lote_confirmada)

    # 6. Obtener características normalizadas del Número de Parte (tblrec_caracteristicas)
    caracteristicas_lista = tblrec_caracteristicas.objects.filter(num_parte=num_parte).order_by('id_caracteristica')

    # 7. Recuperar estado de la inspección en curso o concluida desde ColaInspeccion (o sesión)
    if item_cola:
        malos_medibles_previos = item_cola.malos_medibles
        malos_visuales_previos = item_cola.malos_visuales
        caracteristicas_evaluadas = [str(x) for x in (item_cola.caracteristicas_evaluadas or [])]
        dictamen_concluido = item_cola.dictamen_concluido
        lote_guardado = item_cola.lote_capturado or item_cola.fecha_auditor or ''
        uom_guardado = item_cola.uom_capturado or (registro_base.UOm if registro_base else '') or 'Each'
        veredicto_previo = item_cola.veredicto or 'ACEPTADO'
        total_defectos_previo = item_cola.total_defectos or (malos_medibles_previos + malos_visuales_previos)
    else:
        inspecciones_proceso = request.session.get('inspecciones_proceso', {})
        str_id = str(id_principal)
        datos_proceso = inspecciones_proceso.get(str_id, {})
        malos_medibles_previos = datos_proceso.get('malos_medibles', 0)
        malos_visuales_previos = datos_proceso.get('malos_visuales', 0)
        caracteristicas_evaluadas = [str(x) for x in datos_proceso.get('caracteristicas_evaluadas', [])]
        dictamen_concluido = datos_proceso.get('dictamen_concluido', False)
        lote_guardado = datos_proceso.get('lote', '')
        uom_guardado = datos_proceso.get('uom', '')
        veredicto_previo = datos_proceso.get('veredicto', 'ACEPTADO')
        total_defectos_previo = datos_proceso.get('total_defectos', malos_medibles_previos + malos_visuales_previos)

    dictamen_previo = None
    if dictamen_concluido:
        metricas_ppm = calcular_metricas_rechazo(
            malos_medibles=malos_medibles_previos,
            muestra_medible=muestra_medible,
            malos_visuales=malos_visuales_previos,
            muestra_visual=muestra_visual,
            decimales=2
        )
        dictamen_previo = {
            'concluido': True,
            'veredicto': veredicto_previo,
            'malos_medibles': malos_medibles_previos,
            'malos_visuales': malos_visuales_previos,
            'total_defectos': total_defectos_previo,
            'muestra_medible': muestra_medible,
            'muestra_visual': muestra_visual,
            'lote': lote_guardado,
            'uom': uom_guardado,
            **metricas_ppm
        }

    # 7.1 Persistencia ante recarga (F5) para modal Skip-Lot si ya estaba en curso
    if resultado_skiplot and resultado_skiplot.get('decision') == 'SALTAR':
        str_id = str(id_principal)
        inspecciones = request.session.get('inspecciones_proceso', {})
        datos_sesion_sk = inspecciones.get(str_id, {})
        skiplot_descartado = datos_sesion_sk.get('skiplot_descartado', False)
        lote_cand = (item_cola.lote_capturado if item_cola else '') or datos_sesion_sk.get('lote', '') or lote_guardado
        uom_cand = (item_cola.uom_capturado if item_cola else '') or datos_sesion_sk.get('uom', '') or uom_guardado

        if not skiplot_descartado and not dictamen_concluido:
            if lote_cand or datos_sesion_sk.get('skiplot_activo'):
                aviso_mostrado = datos_sesion_sk.get('skiplot_aviso_recuperacion_mostrado', False)
                resultado_skiplot['recuperado'] = not aviso_mostrado
                resultado_skiplot['lote'] = lote_cand
                resultado_skiplot['uom'] = uom_cand
                if not aviso_mostrado:
                    datos_sesion_sk['skiplot_aviso_recuperacion_mostrado'] = True
                    inspecciones[str_id] = datos_sesion_sk
                    request.session['inspecciones_proceso'] = inspecciones
                    request.session.modified = True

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
        'lote_guardado': lote_guardado,
        'uom_guardado': uom_guardado,
        'caracteristicas_evaluadas': caracteristicas_evaluadas,
        'dictamen_previo': dictamen_previo,
        'resultado_skiplot': resultado_skiplot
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

    # 3. Actualizar contadores de componentes malos en BD (ColaInspeccion) y sesión
    item_cola = ColaInspeccion.objects.filter(
        Q(material_id=id_principal) | Q(material_id_orig=id_principal)
    ).first()

    if resultado == "rechazada":
        if item_cola:
            if es_medible:
                item_cola.malos_medibles += 1
            else:
                item_cola.malos_visuales += 1
            item_cola.total_defectos = item_cola.malos_medibles + item_cola.malos_visuales
            item_cola.estado = 'EN_PROCESO'
            item_cola.save()

    # Soporte para sesión en caso de pruebas locales o fallback
    if 'inspecciones_proceso' not in request.session:
        request.session['inspecciones_proceso'] = {}
    
    str_id = str(id_principal)
    if str_id not in request.session['inspecciones_proceso']:
        request.session['inspecciones_proceso'][str_id] = {
            'malos_medibles': item_cola.malos_medibles if item_cola else 0,
            'malos_visuales': item_cola.malos_visuales if item_cola else 0
        }

    if resultado == "rechazada":
        if es_medible:
            request.session['inspecciones_proceso'][str_id]['malos_medibles'] = (
                item_cola.malos_medibles if item_cola else request.session['inspecciones_proceso'][str_id]['malos_medibles'] + 1
            )
        else:
            request.session['inspecciones_proceso'][str_id]['malos_visuales'] = (
                item_cola.malos_visuales if item_cola else request.session['inspecciones_proceso'][str_id]['malos_visuales'] + 1
            )
        request.session.modified = True

    resp_med = item_cola.malos_medibles if item_cola else request.session['inspecciones_proceso'][str_id]['malos_medibles']
    resp_vis = item_cola.malos_visuales if item_cola else request.session['inspecciones_proceso'][str_id]['malos_visuales']

    return JsonResponse({
        'status': 'success',
        'categoria': 'MEDIBLE' if es_medible else 'VISUAL',
        'resultado': resultado,
        'malos_medibles': resp_med,
        'malos_visuales': resp_vis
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

    item_cola = ColaInspeccion.objects.filter(
        Q(material_id=id_principal) | Q(material_id_orig=id_principal)
    ).first()

    evaluadas = []
    if item_cola:
        evaluadas = list(item_cola.caracteristicas_evaluadas or [])
        if caracteristica_id and str(caracteristica_id) not in [str(x) for x in evaluadas]:
            evaluadas.append(str(caracteristica_id))
            item_cola.caracteristicas_evaluadas = evaluadas
        if lote:
            item_cola.lote_capturado = lote
        if uom:
            item_cola.uom_capturado = uom
        item_cola.estado = 'EN_PROCESO'
        item_cola.save()

    session = getattr(request, 'session', None)
    if session:
        if 'inspecciones_proceso' not in session:
            session['inspecciones_proceso'] = {}

        str_id = str(id_principal)
        if str_id not in session['inspecciones_proceso']:
            session['inspecciones_proceso'][str_id] = {
                'malos_medibles': item_cola.malos_medibles if item_cola else 0,
                'malos_visuales': item_cola.malos_visuales if item_cola else 0,
                'caracteristicas_evaluadas': []
            }

        datos = session['inspecciones_proceso'][str_id]
        evaluadas_sesion = datos.setdefault('caracteristicas_evaluadas', [])
        if caracteristica_id and str(caracteristica_id) not in [str(x) for x in evaluadas_sesion]:
            evaluadas_sesion.append(str(caracteristica_id))

        if lote:
            datos['lote'] = lote
        if uom:
            datos['uom'] = uom

        session.modified = True
        if not evaluadas:
            evaluadas = evaluadas_sesion

    return JsonResponse({'status': 'success', 'evaluadas': evaluadas})


def reiniciar_inspeccion_ajax(request):
    """
    Descarta la inspección en curso y borra los defectos y lecturas
    guardadas en la base de datos (ColaInspeccion) y sesión para reiniciar el proceso limpiamente a 0.
    """
    if request.method != 'POST':
        return JsonResponse({'status': 'error', 'message': 'Método no permitido'}, status=405)

    id_principal = request.POST.get('id_principal')
    if not id_principal:
        return JsonResponse({'status': 'error', 'message': 'ID principal requerido'}, status=400)

    item_cola = ColaInspeccion.objects.filter(
        Q(material_id=id_principal) | Q(material_id_orig=id_principal)
    ).first()

    if item_cola:
        item_cola.malos_medibles = 0
        item_cola.malos_visuales = 0
        item_cola.total_defectos = 0
        item_cola.caracteristicas_evaluadas = []
        item_cola.lote_capturado = ''
        item_cola.uom_capturado = ''
        item_cola.dictamen_concluido = False
        item_cola.veredicto = ''
        item_cola.estado = 'PENDIENTE'
        item_cola.save()

    session = getattr(request, 'session', None)
    if session and 'inspecciones_proceso' in session:
        str_id = str(id_principal)
        if str_id in session['inspecciones_proceso']:
            del session['inspecciones_proceso'][str_id]
            session.modified = True

    return JsonResponse({'status': 'success', 'message': 'Inspección reiniciada correctamente a 0 defectos.'})


def dictamen_final_ajax(request):
    """
    Evalúa el total de componentes malos en BD/sesión y emite el veredicto definitivo del lote (C=0).
    Registra el estado concluido para prevenir conteos dobles o pérdida al recargar.
    """
    if request.method != 'POST':
        return JsonResponse({'status': 'error', 'message': 'Método no permitido'}, status=405)

    id_principal = request.POST.get('id_principal')
    lote = request.POST.get('lote', '').strip()
    uom = request.POST.get('uom', '').strip()

    item_cola = ColaInspeccion.objects.filter(
        Q(material_id=id_principal) | Q(material_id_orig=id_principal),
        estado__in=['PENDIENTE', 'EN_PROCESO']
    ).first()

    inspecciones = request.session.get('inspecciones_proceso', {})
    str_id = str(id_principal)
    if str_id not in inspecciones:
        inspecciones[str_id] = {
            'malos_medibles': item_cola.malos_medibles if item_cola else 0,
            'malos_visuales': item_cola.malos_visuales if item_cola else 0,
            'caracteristicas_evaluadas': item_cola.caracteristicas_evaluadas if item_cola else []
        }

    datos_lote = inspecciones[str_id]
    malos_med = item_cola.malos_medibles if item_cola else datos_lote.get('malos_medibles', 0)
    malos_vis = item_cola.malos_visuales if item_cola else datos_lote.get('malos_visuales', 0)
    total_malos = malos_med + malos_vis
    
    # REGLA DE NEGOCIO C=0: 1 defecto o más = RECHAZADO
    estado = "RECHAZADO" if total_malos > 0 else "ACEPTADO"

    # Obtener tamaños de muestra AQL para cálculo de PPMs
    try:
        muestra_med = int(request.POST.get('muestra_medible', 0))
    except (ValueError, TypeError):
        muestra_med = 0

    try:
        muestra_vis = int(request.POST.get('muestra_visual', 0))
    except (ValueError, TypeError):
        muestra_vis = 0

    # Fallback si no vinieron en POST
    if muestra_med <= 0 or muestra_vis <= 0:
        registro_base = MaterialInspec.objects.filter(id=id_principal).first()
        if registro_base:
            num_parte = (registro_base.Item or '').strip()
            proveedor_actual = (registro_base.Supplier or '').strip()
            partprov = tblrec_partprov.objects.filter(num_parte=num_parte, proveedor=proveedor_actual).first()
            if not partprov:
                partprov = tblrec_partprov.objects.filter(num_parte=num_parte).first()
            cantidad_lote = (item_cola.cantidad_confirmada if item_cola else 0) or registro_base.qty or 0
            if partprov:
                if muestra_med <= 0 and partprov.aql_actual_medible is not None:
                    muestra_med = obtener_muestra_aql(cantidad_lote, partprov.aql_actual_medible)
                if muestra_vis <= 0 and partprov.aql_actual_visual is not None:
                    muestra_vis = obtener_muestra_aql(cantidad_lote, partprov.aql_actual_visual)

    metricas_ppm = calcular_metricas_rechazo(
        malos_medibles=malos_med,
        muestra_medible=muestra_med,
        malos_visuales=malos_vis,
        muestra_visual=muestra_vis,
        decimales=2
    )
    
    if item_cola:
        item_cola.dictamen_concluido = True
        item_cola.veredicto = estado
        item_cola.total_defectos = total_malos
        if lote:
            item_cola.lote_capturado = lote
        if uom:
            item_cola.uom_capturado = uom
        item_cola.save()

    datos_lote['dictamen_concluido'] = True
    datos_lote['veredicto'] = estado
    datos_lote['total_defectos'] = total_malos
    datos_lote['muestra_medible'] = muestra_med
    datos_lote['muestra_visual'] = muestra_vis
    datos_lote.update(metricas_ppm)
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
        'muestra_medible': muestra_med,
        'muestra_visual': muestra_vis,
        'lote': (item_cola.lote_capturado if item_cola else '') or datos_lote.get('lote', ''),
        'uom': (item_cola.uom_capturado if item_cola else '') or datos_lote.get('uom', ''),
        **metricas_ppm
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

    # Consultar configuración de la parte/proveedor (para actualización de métricas Skip-Lot posteriores)
    partprov = tblrec_partprov.objects.filter(num_parte=numero_parte_inspeccionado, proveedor=proveedor_item).first()
    if not partprov:
        partprov = tblrec_partprov.objects.filter(num_parte=numero_parte_inspeccionado, proveedor__iexact=proveedor_item).first()
    if not partprov:
        partprov = tblrec_partprov.objects.filter(num_parte=numero_parte_inspeccionado).first()

    # Si hay comentarios del auditor se registran; para lotes inspeccionados manualmente
    # NO debe marcarse 'SKIPLOT' (solo aplica cuando la inspección se salta vía aprobar_skiplot_lote_ajax)
    descripcion_final = comentarios[:50] if comentarios else ""

    # Identificar inspector en turno
    user = getattr(request, 'user', None)
    session = getattr(request, 'session', None)
    if user and getattr(user, 'is_authenticated', False):
        inspector_nombre = user.username
    elif session and hasattr(session, 'get') and session.get('usuario_autenticado'):
        inspector_nombre = session.get('usuario_autenticado')
    else:
        inspector_nombre = 'Auditor'

    # Recuperar datos acumulados de cola y sesión para persistir información íntegra
    item_cola = ColaInspeccion.objects.filter(
        Q(material_id=id_principal) | Q(material_id_orig=id_principal)
    ).first()

    str_id = str(id_principal)
    datos_sesion = request.session.get('inspecciones_proceso', {}).get(str_id, {})

    cant_lote_val = str((item_cola.cantidad_confirmada if item_cola and item_cola.cantidad_confirmada else 0) or (registro_base.qty if registro_base else 0) or 0)
    uom_val = str((item_cola.uom_capturado if item_cola and item_cola.uom_capturado else '') or (registro_base.UOm if registro_base else '') or 'Each')
    aql_med_val = str(partprov.aql_actual_medible if partprov and partprov.aql_actual_medible is not None else (partprov.aql_orig_medible if partprov else '1.0'))
    aql_vis_val = str(partprov.aql_actual_visual if partprov and partprov.aql_actual_visual is not None else (partprov.aql_orig_visual if partprov else '1.0'))
    ppm_med = str(datos_sesion.get('ppm_medibles_str') or datos_sesion.get('ppm_medibles') or '0.00 PPM')
    ppm_tot = str(datos_sesion.get('ppm_totales_str') or datos_sesion.get('ppm_totales') or '0.00 PPM')
    m_med = parse_int_or_none(request.POST.get('muestra_medible')) or datos_sesion.get('muestra_medible')
    m_vis = parse_int_or_none(request.POST.get('muestra_visual')) or datos_sesion.get('muestra_visual')
    f_manuf = getattr(registro_base, 'DateT', None) or getattr(registro_base, 'Fecha', None) or datetime.now()

    # Insertar en tblrec_registros con campos numéricos sanitizados e información acumulada completa
    try:
        nuevo_registro = RegistroInspeccion.objects.create(
            fecha=datetime.now().strftime('%Y-%m-%d'),
            hora_inspeccion=datetime.now().strftime('%H:%M:%S'),
            fecha_manufactura=f_manuf,
            num_or=parse_int_or_none(num_or),
            num_desviacion=parse_int_or_none(num_desviacion),
            num_scar=parse_int_or_none(num_scar),
            descripcion=descripcion_final[:50],
            inspector=inspector_nombre[:50],
            lote=str(parse_int_or_none(lote) or lote or '0')[:50],
            proveedor=proveedor_item[:50],
            componente=componente_item[:255],
            estado=(estado or 'ACEPTADO')[:50],
            num_parte=numero_parte_inspeccionado[:255],
            cantidad_lote=cant_lote_val[:53],
            tipo_lote=uom_val[:50],
            aql_medible=aql_med_val[:53],
            aql_visual=aql_vis_val[:53],
            muestra_medible=m_med,
            muestra_visual=m_vis,
            ppms_medibles=ppm_med[:50],
            ppms_totales=ppm_tot[:50],
        )

        # Actualización del motor dinámico Skip-Lot (ISO 2859-3)
        if partprov:
            from adm_numeros.services_skiplot import procesar_resultado_inspeccion
            cantidad_lote_total = (registro_base.qty if registro_base else 0)
            aql_evaluado = partprov.aql_actual_visual or partprov.aql_actual_medible or 1.0
            muestra_piezas_n = obtener_muestra_aql(cantidad_lote_total, aql_evaluado)
            es_aprobado = (nuevo_registro.estado or '').strip().upper() == 'ACEPTADO'
            procesar_resultado_inspeccion(
                partprov=partprov,
                aprobado=es_aprobado,
                piezas_auditadas=muestra_piezas_n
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

    # 1. Eliminar de ColaInspeccion en BD (garantiza que desaparezca para todos los usuarios)
    ColaInspeccion.objects.filter(
        Q(material_id=id_principal) | Q(material_id_orig=id_principal)
    ).delete()

    # 2. Eliminar de las estructuras de sesión temporal
    if session and hasattr(session, '__contains__'):
        if 'items_auditados' in session and str(id_principal) in session['items_auditados']:
            del session['items_auditados'][str(id_principal)]
            
        if 'inspecciones_proceso' in session and str(id_principal) in session['inspecciones_proceso']:
            del session['inspecciones_proceso'][str(id_principal)]
            
        session.modified = True

    # 3. Eliminar de tblrec_materialinspeccion para que desaparezca definitivamente de la cola de listado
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


@login_required(login_url='main:login')
@permiso_modulo_requerido('acceso_listado')
def evaluar_skiplot_lote_ajax(request):
    """
    Evalúa en tiempo real si el lote ingresado con su UOM califica para salteo
    probabilístico Skip-Lot (ISO 2859-3) o si debe continuar a inspección física C=0.
    """
    id_principal = request.POST.get('id_principal') or request.GET.get('id_principal')
    lote = (request.POST.get('lote') or request.GET.get('lote') or '').strip()
    uom = (request.POST.get('uom') or request.GET.get('uom') or '').strip()

    registro_base = MaterialInspec.objects.filter(id=id_principal).first()
    item_cola = ColaInspeccion.objects.filter(
        Q(material_id=id_principal) | Q(material_id_orig=id_principal)
    ).first()

    if not registro_base and item_cola:
        registro_base = item_cola.material or MaterialInspec.objects.filter(id=item_cola.material_id_orig).first()

    if not registro_base and not item_cola:
        return JsonResponse({'status': 'error', 'message': 'Material no encontrado'}, status=404)

    num_parte = ((registro_base.Item if registro_base else item_cola.num_parte) or '').strip()
    proveedor = ((registro_base.Supplier if registro_base else '') or '').strip()
    cantidad_lote = (item_cola.cantidad_confirmada if item_cola and item_cola.cantidad_confirmada else (registro_base.qty if registro_base else 0)) or 0

    # Persistir preliminarmente lote y UOM en la cola y sesión si se suministraron
    if item_cola and (lote or uom):
        cambios = []
        if lote and item_cola.lote_capturado != lote:
            item_cola.lote_capturado = lote
            cambios.append('lote_capturado')
        if uom and item_cola.uom_capturado != uom:
            item_cola.uom_capturado = uom
            cambios.append('uom_capturado')
        if cambios:
            item_cola.save(update_fields=cambios)

    session = getattr(request, 'session', None)
    if session is not None and (lote or uom):
        inspecciones = session.setdefault('inspecciones_proceso', {})
        str_id = str(id_principal)
        datos_lote = inspecciones.setdefault(str_id, {})
        if lote:
            datos_lote['lote'] = lote
        if uom:
            datos_lote['uom'] = uom
        if hasattr(session, 'modified'):
            session.modified = True

    partprov = tblrec_partprov.objects.filter(num_parte=num_parte, proveedor=proveedor).first()
    if not partprov:
        partprov = tblrec_partprov.objects.filter(num_parte=num_parte, proveedor__iexact=proveedor).first()
    if not partprov:
        partprov = tblrec_partprov.objects.filter(num_parte=num_parte).first()

    if not partprov or not partprov.skip_lot_habilitado:
        return JsonResponse({
            'status': 'success',
            'es_skiplot': False,
            'decision': 'INSPECCIONAR',
            'auditoria_sorpresa': False,
            'estado_skiplot': partprov.estado_skiplot if partprov else 'CALIFICANDO',
            'motivo': 'Skip-Lot deshabilitado o no configurado para este material.'
        })

    from adm_numeros.services_skiplot import evaluar_lote_skiplot
    resultado = evaluar_lote_skiplot(partprov, cantidad_lote=cantidad_lote)

    # Persistir en sesión para recuperación ante recargas accidentales (F5)
    if session is not None:
        inspecciones = session.setdefault('inspecciones_proceso', {})
        str_id = str(id_principal)
        datos_lote = inspecciones.setdefault(str_id, {})
        if lote:
            datos_lote['lote'] = lote
        if uom:
            datos_lote['uom'] = uom
        if resultado.get('decision') == 'SALTAR':
            datos_lote['skiplot_activo'] = True
            datos_lote['skiplot_descartado'] = False
            datos_lote['skiplot_aviso_recuperacion_mostrado'] = False
        if hasattr(session, 'modified'):
            session.modified = True

    return JsonResponse({
        'status': 'success',
        'es_skiplot': (resultado.get('decision') == 'SALTAR'),
        'decision': resultado.get('decision'),
        'auditoria_sorpresa': resultado.get('auditoria_sorpresa', False),
        'estado_skiplot': resultado.get('estado_skiplot', 'CALIFICANDO'),
        'motivo': resultado.get('motivo', ''),
        'num_parte': num_parte,
        'proveedor': proveedor or partprov.proveedor,
        'cantidad_lote': cantidad_lote,
        'lote': lote,
        'uom': uom,
    })


@login_required(login_url='main:login')
@permiso_modulo_requerido('acceso_listado')
def descartar_skiplot_ajax(request):
    """
    Registra que el auditor decidió descartar el salteo Skip-Lot voluntariamente
    para auditar de forma manual, evitando que el modal vuelva a reaparecer ante F5.
    """
    if request.method != 'POST':
        return JsonResponse({'status': 'error', 'message': 'Método no permitido'}, status=405)

    id_principal = request.POST.get('id_principal')
    session = getattr(request, 'session', None)
    if session is not None and id_principal:
        inspecciones = session.setdefault('inspecciones_proceso', {})
        str_id = str(id_principal)
        datos_lote = inspecciones.setdefault(str_id, {})
        datos_lote['skiplot_descartado'] = True
        datos_lote['skiplot_activo'] = False
        if hasattr(session, 'modified'):
            session.modified = True

    return JsonResponse({'status': 'success', 'descartado': True})


@login_required(login_url='main:login')
@permiso_modulo_requerido('acceso_listado')
def aprobar_skiplot_lote_ajax(request):
    """
    Ejecuta la aprobación inmediata a inventario del lote que calificó como SALTAR
    según la norma ISO 2859-3:
    - Genera RegistroInspeccion como ACEPTADO con descripción SKIPLOT.
    - Remueve el material de ColaInspeccion y MaterialInspec.
    - Registra trazabilidad en django_admin_log.
    - Redirige a la cola de prioridades.
    """
    if request.method != 'POST':
        return JsonResponse({'status': 'error', 'message': 'Método no permitido'}, status=405)

    id_principal = request.POST.get('id_principal')
    lote = (request.POST.get('lote') or '').strip()
    uom = (request.POST.get('uom') or '').strip()

    registro_base = MaterialInspec.objects.filter(id=id_principal).first()
    item_cola = ColaInspeccion.objects.filter(
        Q(material_id=id_principal) | Q(material_id_orig=id_principal)
    ).first()

    if not registro_base and item_cola:
        registro_base = item_cola.material or MaterialInspec.objects.filter(id=item_cola.material_id_orig).first()

    if not registro_base and not item_cola:
        return JsonResponse({'status': 'error', 'message': f'No se encontró el registro de material #{id_principal}.'}, status=404)

    num_parte = ((registro_base.Item if registro_base else item_cola.num_parte) or '').strip()
    proveedor = ((registro_base.Supplier if registro_base else '') or '').strip()

    partprov = tblrec_partprov.objects.filter(num_parte=num_parte, proveedor=proveedor).first()
    if not partprov:
        partprov = tblrec_partprov.objects.filter(num_parte=num_parte, proveedor__iexact=proveedor).first()
    if not partprov:
        partprov = tblrec_partprov.objects.filter(num_parte=num_parte).first()

    if not partprov:
        return JsonResponse({'status': 'error', 'message': 'No se encontró relación parte-proveedor.'}, status=404)

    from adm_numeros.services_skiplot import procesar_salteo_automatico
    inspector_nombre = request.user.username if request.user.is_authenticated else 'Sistema Skip-Lot (ISO 2859-3)'

    try:
        nuevo_registro = procesar_salteo_automatico(
            partprov=partprov,
            material_inspec=registro_base or item_cola,
            lote_str=lote or "0",
            inspector_nombre=inspector_nombre,
            usuario_django=request.user,
            id_material=id_principal
        )
    except Exception as e:
        import traceback
        traceback.print_exc()
        return JsonResponse({
            'status': 'error',
            'message': f'Error al registrar en base de datos: {str(e)}'
        }, status=500)

    # Limpiar sesiones temporales si existían
    session = getattr(request, 'session', None)
    if session and hasattr(session, '__contains__'):
        if 'items_auditados' in session and str(id_principal) in session['items_auditados']:
            del session['items_auditados'][str(id_principal)]
        if 'inspecciones_proceso' in session and str(id_principal) in session['inspecciones_proceso']:
            del session['inspecciones_proceso'][str(id_principal)]
        session.modified = True

    messages.success(
        request,
        f"Lote {lote} ({num_parte}) liberado y aprobado automáticamente a inventario disponible por regla Skip-Lot (ISO 2859-3)."
    )

    return JsonResponse({
        'status': 'success',
        'message': f'Lote {lote} aprobado y liberado exitosamente.',
        'url_redireccion': reverse('listado_inspeccion:prioridades'),
    })

