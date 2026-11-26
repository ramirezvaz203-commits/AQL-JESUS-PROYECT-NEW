"""
=============================================================================
VISTAS: ESTACIÓN DE INSPECCIÓN FÍSICA AQL C=0 Y SKIP-LOT - NIDEC AQL
=============================================================================
Controla el flujo integral de la estación de auditoría física:
- Cálculo estadístico de tamaño de muestra (Tablas Militares AQL C=0).
- Evaluación de elegibilidad y salteo automático Skip-Lot (ISO 2859-3).
- Captura de lecturas dimensionales (Medibles) y atributos (Visuales).
- Emisión de dictamen final, registro en `RegistroInspeccion`, actualización
  de severidad AQL (Switching Rules) y transición automática al siguiente lote.
=============================================================================
"""

import json
import logging
import math
import os
import random
import uuid
from datetime import datetime

logger = logging.getLogger(__name__)

from django.conf import settings
from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.contrib.admin.models import LogEntry, ADDITION
from django.contrib.contenttypes.models import ContentType
from django.utils import timezone
from main.decorators import permiso_modulo_requerido
from django.http import JsonResponse, FileResponse, Http404
from django.shortcuts import render, get_object_or_404, redirect
from django.urls import reverse
from django.views.decorators.clickjacking import xframe_options_sameorigin

from django.db.models import Q
from nidec_aql_web.timezone_utils import ahora_local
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
    calcular_metricas_rechazo,
    obtener_planta_usuario,
)
from reportes.models import RegistroInspeccion, DetalleInspeccion


def _obtener_nombre_auditor_responsable(user):
    """
    Retorna '<primer nombre> <primer apellido>' del usuario autenticado para
    mostrarlo en el campo de Auditor Responsable; si no tiene nombre o apellido
    registrado, usa su username.
    """
    if not user or not getattr(user, 'is_authenticated', False):
        return 'Auditor'
    first_parts = (getattr(user, 'first_name', '') or '').strip().split()
    last_parts = (getattr(user, 'last_name', '') or '').strip().split()
    primer_nombre = first_parts[0] if first_parts else ''
    primer_apellido = last_parts[0] if last_parts else ''
    nombre_completo = ' '.join(p for p in (primer_nombre, primer_apellido) if p)
    return nombre_completo or user.username


def _inspeccion_tiene_caracteristicas_analizadas(item_cola, datos_sesion=None):
    """
    Determina si la inspección del lote ya fue iniciada con al menos una característica
    analizada (evaluada o con lecturas/defectos registrados) en BD o en sesión.
    """
    if item_cola:
        if item_cola.caracteristicas_evaluadas or item_cola.lecturas_detalle:
            return True
        if (item_cola.malos_medibles or 0) > 0 or (item_cola.malos_visuales or 0) > 0:
            return True

    if isinstance(datos_sesion, dict):
        if datos_sesion.get('caracteristicas_evaluadas') or datos_sesion.get('lecturas_detalle'):
            return True
        if (datos_sesion.get('malos_medibles') or 0) > 0 or (datos_sesion.get('malos_visuales') or 0) > 0:
            return True

    return False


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
    # NOTA: No se asigna un proveedor al azar si el proveedor de recepción no coincide con tblrec_partprov.
    inspecciones_proceso_all = request.session.get('inspecciones_proceso', {})
    datos_proceso_actual = inspecciones_proceso_all.get(str(id_principal), {})
    proveedor_sesion = (datos_proceso_actual.get('proveedor_seleccionado') or '').strip()

    partprov = None
    if proveedor_sesion:
        partprov = tblrec_partprov.objects.filter(num_parte=num_parte, proveedor__iexact=proveedor_sesion).first()
        if partprov and registro_base and registro_base.Supplier != partprov.proveedor:
            registro_base.Supplier = partprov.proveedor
            registro_base.save(update_fields=['Supplier'])
            proveedor_actual = partprov.proveedor

    if not partprov and proveedor_actual and proveedor_actual.upper() not in ('N/A', 'DESCONOCIDO', '---', ''):
        partprov = tblrec_partprov.objects.filter(num_parte=num_parte, proveedor=proveedor_actual).first()
        if not partprov:
            partprov = tblrec_partprov.objects.filter(num_parte=num_parte, proveedor__iexact=proveedor_actual).first()
        if not partprov:
            partprov = tblrec_partprov.objects.filter(num_parte=num_parte, proveedor__icontains=proveedor_actual).first()

    proveedor_identificado = partprov is not None

    # Construir lista de proveedores asociados a este Número de Parte para el dropdown obligatorio
    proveedores_parte_qs = tblrec_partprov.objects.filter(num_parte=num_parte).order_by('proveedor')
    proveedores_asociados = []
    proveedores_vistos = set()
    for pp in proveedores_parte_qs:
        nom_prov = (pp.proveedor or '').strip()
        if nom_prov and nom_prov.upper() not in proveedores_vistos:
            proveedores_vistos.add(nom_prov.upper())
            aql_m = pp.aql_actual_medible if pp.aql_actual_medible is not None else (pp.aql_orig_medible if pp.aql_orig_medible is not None else 1.0)
            aql_v = pp.aql_actual_visual if pp.aql_actual_visual is not None else (pp.aql_orig_visual if pp.aql_orig_visual is not None else 1.0)
            proveedores_asociados.append({
                'proveedor': nom_prov,
                'aql_medible': aql_m,
                'aql_visual': aql_v,
                'muestra_medible': obtener_muestra_aql(cantidad_lote_confirmada, aql_m),
                'muestra_visual': obtener_muestra_aql(cantidad_lote_confirmada, aql_v),
            })

    if not proveedores_asociados:
        for nom_prov in tblrec_partprov.objects.values_list('proveedor', flat=True).distinct().order_by('proveedor'):
            nom_clean = (nom_prov or '').strip()
            if nom_clean and nom_clean.upper() not in proveedores_vistos:
                proveedores_vistos.add(nom_clean.upper())
                proveedores_asociados.append({
                    'proveedor': nom_clean,
                    'aql_medible': 1.0,
                    'aql_visual': 1.0,
                    'muestra_medible': obtener_muestra_aql(cantidad_lote_confirmada, 1.0),
                    'muestra_visual': obtener_muestra_aql(cantidad_lote_confirmada, 1.0),
                })

    # 5. Cálculos AQL C=0 (Si el proveedor fue identificado; de lo contrario se actualiza al elegir del dropdown)
    if partprov:
        aql_medible_nivel = partprov.aql_actual_medible if partprov.aql_actual_medible is not None else (partprov.aql_orig_medible or 1.0)
        aql_visual_nivel = partprov.aql_actual_visual if partprov.aql_actual_visual is not None else (partprov.aql_orig_visual or 1.0)
        muestra_medible = obtener_muestra_aql(cantidad_lote_confirmada, aql_medible_nivel)
        muestra_visual = obtener_muestra_aql(cantidad_lote_confirmada, aql_visual_nivel)
    else:
        aql_medible_nivel = None
        aql_visual_nivel = None
        muestra_medible = 0
        muestra_visual = 0

    inspeccion_iniciada_con_avance = _inspeccion_tiene_caracteristicas_analizadas(
        item_cola,
        datos_proceso_actual
    )

    # 5.1 Evaluación de Skip-Lot (ISO 2859-3)
    resultado_skiplot = None
    if partprov and partprov.skip_lot_habilitado:
        from adm_numeros.services_skiplot import evaluar_lote_skiplot
        resultado_skiplot = evaluar_lote_skiplot(
            partprov,
            cantidad_lote=cantidad_lote_confirmada,
            inspeccion_iniciada=inspeccion_iniciada_con_avance
        )

    # 6. Obtener características normalizadas del Número de Parte (tblrec_caracteristicas)
    caracteristicas_lista = tblrec_caracteristicas.objects.filter(num_parte=num_parte).order_by('id_caracteristica')
    sin_caracteristicas = not caracteristicas_lista.exists()

    # 7. Recuperar estado de la inspección en curso o concluida desde ColaInspeccion (o sesión)
    # NOTA: No se precargan valores por defecto para lote ni UOM; el auditor debe ingresarlos manualmente.
    if item_cola:
        malos_medibles_previos = item_cola.malos_medibles
        malos_visuales_previos = item_cola.malos_visuales
        caracteristicas_evaluadas = [str(x) for x in (item_cola.caracteristicas_evaluadas or [])]
        lecturas_previas = list(item_cola.lecturas_detalle or [])
        dictamen_concluido = item_cola.dictamen_concluido
        lote_guardado = (item_cola.lote_capturado or '').strip()
        uom_guardado = (item_cola.uom_capturado or '').strip()
        veredicto_previo = item_cola.veredicto or 'ACEPTADO'
        total_defectos_previo = item_cola.total_defectos or (malos_medibles_previos + malos_visuales_previos)
    else:
        inspecciones_proceso = request.session.get('inspecciones_proceso', {})
        str_id = str(id_principal)
        datos_proceso = inspecciones_proceso.get(str_id, {})
        malos_medibles_previos = datos_proceso.get('malos_medibles', 0)
        malos_visuales_previos = datos_proceso.get('malos_visuales', 0)
        caracteristicas_evaluadas = [str(x) for x in datos_proceso.get('caracteristicas_evaluadas', [])]
        lecturas_previas = list(datos_proceso.get('lecturas_detalle', []))
        dictamen_concluido = datos_proceso.get('dictamen_concluido', False)
        lote_guardado = (datos_proceso.get('lote', '') or '').strip()
        uom_guardado = (datos_proceso.get('uom', '') or '').strip()
        veredicto_previo = datos_proceso.get('veredicto', 'ACEPTADO')
        total_defectos_previo = datos_proceso.get('total_defectos', malos_medibles_previos + malos_visuales_previos)

    caracteristicas_con_rechazo = [
        str(lec.get('caracteristica_id'))
        for lec in lecturas_previas
        if lec.get('resultado') == 'rechazada' and lec.get('caracteristica_id')
    ]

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

    # 7.1 Persistencia ante recarga (F5) para modal Skip-Lot solo si el auditor ya ingresó Lote y UOM
    # y aún no ha iniciado el análisis de ninguna característica
    if resultado_skiplot and resultado_skiplot.get('decision') == 'SALTAR' and not inspeccion_iniciada_con_avance:
        str_id = str(id_principal)
        inspecciones = request.session.get('inspecciones_proceso', {})
        datos_sesion_sk = inspecciones.get(str_id, {})
        skiplot_descartado = datos_sesion_sk.get('skiplot_descartado', False)
        lote_cand = ((item_cola.lote_capturado if item_cola else '') or datos_sesion_sk.get('lote', '') or lote_guardado).strip()
        uom_cand = ((item_cola.uom_capturado if item_cola else '') or datos_sesion_sk.get('uom', '') or uom_guardado).strip()

        if not skiplot_descartado and not dictamen_concluido:
            if lote_cand and uom_cand and datos_sesion_sk.get('skiplot_activo'):
                aviso_mostrado = datos_sesion_sk.get('skiplot_aviso_recuperacion_mostrado', False)
                resultado_skiplot['recuperado'] = not aviso_mostrado
                resultado_skiplot['lote'] = lote_cand
                resultado_skiplot['uom'] = uom_cand
                if not aviso_mostrado:
                    datos_sesion_sk['skiplot_aviso_recuperacion_mostrado'] = True
                    inspecciones[str_id] = datos_sesion_sk
                    request.session['inspecciones_proceso'] = inspecciones
                    request.session.modified = True

    # 7.2 Verificación de Alerta de Calidad activa configurada en adm_numparte
    tiene_alerta_catalogo = tblrec_catalogonp.objects.filter(
        num_parte__iexact=num_parte,
        alerta_calidad=True
    ).exists()
    tiene_alerta_partprov = tblrec_partprov.objects.filter(
        num_parte__num_parte__iexact=num_parte,
        alerta_calidad=True
    ).exists()

    tiene_rechazo_previo = bool(tiene_alerta_catalogo or tiene_alerta_partprov)
    lote_rechazado_previo = None
    total_rechazos_pendientes = 1 if tiene_rechazo_previo else 0

    # 8. Preparar contexto para la plantilla (incluye Sub-ID de 6 dígitos trazable de extremo a extremo)
    sub_id_actual = item_cola.id_subitem if (item_cola and item_cola.id_subitem) else None
    if not sub_id_actual:
        sub_id_ses = request.session.get('items_auditados', {}).get(str(id_principal), {}).get('IdSubItem')
        try:
            sub_id_actual = int(sub_id_ses) if sub_id_ses else None
        except (ValueError, TypeError):
            sub_id_actual = None
    # Si el lote ingresó sin Sub-ID previo o fuera de rango, generar uno aleatorio de 6 dígitos y persistirlo
    if not sub_id_actual or not (100000 <= int(sub_id_actual) <= 999999):
        sub_id_actual = random.randint(100000, 999999)
        if item_cola:
            item_cola.id_subitem = sub_id_actual
            item_cola.save(update_fields=['id_subitem'])

    context = {
        'id_principal': id_principal,
        'sub_id': sub_id_actual,
        'auditor': _obtener_nombre_auditor_responsable(request.user),
        'num_parte': num_parte,
        'componente': componente,
        'descripcion': componente,
        'cantidad_lote': cantidad_lote_confirmada,
        'fecha_inspeccion': ahora_local().strftime("%m/%d/%Y"),
        'proveedor': partprov.proveedor if partprov else 'Proveedor no identificado',
        'proveedor_original': proveedor_actual,
        'proveedor_identificado': proveedor_identificado,
        'proveedores_asociados': proveedores_asociados,
        'sin_caracteristicas': sin_caracteristicas,
        
        # Alerta de rechazos previos sin corrección
        'tiene_rechazo_previo': tiene_rechazo_previo,
        'lote_rechazado_previo': lote_rechazado_previo,
        'total_rechazos_pendientes': total_rechazos_pendientes,
        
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
        'caracteristicas_con_rechazo': list(set(caracteristicas_con_rechazo)),
        'lecturas_previas': lecturas_previas,
        'lecturas_previas_json': json.dumps(lecturas_previas),
        'dictamen_previo': dictamen_previo,
        'resultado_skiplot': resultado_skiplot
    }
    
    return render(request, 'listado_inspeccion/inspeccion.html', context)


def evaluar_medicion_ajax(request):
    """
    Recibe la medición vía AJAX, evalúa si es medible o visual,
    compara contra tolerancias, registra el detalle de la lectura para la pieza
    y actualiza los contadores en la base de datos (ColaInspeccion) y sesión.
    """
    if request.method != 'POST':
        return JsonResponse({'status': 'error', 'message': 'Método no permitido'}, status=405)

    caracteristica_id = request.POST.get('caracteristica_id')
    valor_capturado = request.POST.get('valor_capturado')  # Lectura del auditor o 'bueno'/'malo'
    id_principal = request.POST.get('id_principal')
    pieza_num = request.POST.get('pieza_num')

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
            limite_min = carac.limite_min
            limite_max = carac.limite_max

            # Validación preventiva: rechazar NaN/Inf o características sin límites configurados
            if not math.isfinite(val) or limite_min is None or limite_max is None:
                resultado = "rechazada"
            # Validación: valor dentro del rango de especificación [nominal - |menos|, nominal + |mas|]
            elif not ((limite_min - 1e-9) <= val <= (limite_max + 1e-9)):
                resultado = "rechazada"
        except (ValueError, TypeError):
            resultado = "rechazada"
    else:
        # Característica VISUAL ('bueno' o 'malo')
        if str(valor_capturado).strip().lower() == 'malo':
            resultado = "rechazada"

    # 3. Actualizar contadores y lecturas en BD (ColaInspeccion) y sesión
    item_cola = ColaInspeccion.objects.filter(
        Q(material_id=id_principal) | Q(material_id_orig=id_principal)
    ).first()

    lecturas_actuales = []
    if item_cola and item_cola.lecturas_detalle:
        lecturas_actuales = list(item_cola.lecturas_detalle)
    else:
        str_id = str(id_principal)
        sesion_proc = request.session.get('inspecciones_proceso', {}).get(str_id, {})
        lecturas_actuales = list(sesion_proc.get('lecturas_detalle', []))

    num_pieza_int = int(pieza_num) if (pieza_num and str(pieza_num).isdigit()) else (
        len([l for l in lecturas_actuales if str(l.get('caracteristica_id')) == str(carac.id_caracteristica)]) + 1
    )

    lectura_nueva = {
        'id': str(uuid.uuid4())[:8],
        'pieza_num': num_pieza_int,
        'caracteristica_id': str(carac.id_caracteristica),
        'caracteristica_nombre': str(carac.caracteristica),
        'especificacion': carac.texto_display,
        'categoria': 'MEDIBLE' if es_medible else 'VISUAL',
        'valor_capturado': str(valor_capturado).strip(),
        'resultado': resultado,
        'metodo': carac.met_inspeccion or 'General',
        'hora': ahora_local().strftime('%H:%M:%S'),
        'corregido': False
    }
    lecturas_actuales.append(lectura_nueva)

    if item_cola:
        # Persistir lectura y actualizar contadores con resguardo contra nulos en ColaInspeccion
        item_cola.lecturas_detalle = lecturas_actuales
        if resultado == "rechazada":
            if es_medible:
                item_cola.malos_medibles = (item_cola.malos_medibles or 0) + 1
            else:
                item_cola.malos_visuales = (item_cola.malos_visuales or 0) + 1
            item_cola.total_defectos = (item_cola.malos_medibles or 0) + (item_cola.malos_visuales or 0)
        item_cola.estado = 'EN_PROCESO'
        item_cola.save()

    # Soporte para sesión en caso de pruebas locales o fallback
    if 'inspecciones_proceso' not in request.session:
        request.session['inspecciones_proceso'] = {}
    
    str_id = str(id_principal)
    if str_id not in request.session['inspecciones_proceso']:
        request.session['inspecciones_proceso'][str_id] = {
            'malos_medibles': item_cola.malos_medibles if item_cola else 0,
            'malos_visuales': item_cola.malos_visuales if item_cola else 0,
            'lecturas_detalle': []
        }

    request.session['inspecciones_proceso'][str_id]['lecturas_detalle'] = lecturas_actuales
    request.session['inspecciones_proceso'][str_id]['skiplot_activo'] = False
    request.session['inspecciones_proceso'][str_id]['skiplot_descartado'] = True

    if resultado == "rechazada":
        if es_medible:
            request.session['inspecciones_proceso'][str_id]['malos_medibles'] = (
                item_cola.malos_medibles if item_cola else request.session['inspecciones_proceso'][str_id].get('malos_medibles', 0) + 1
            )
        else:
            request.session['inspecciones_proceso'][str_id]['malos_visuales'] = (
                item_cola.malos_visuales if item_cola else request.session['inspecciones_proceso'][str_id].get('malos_visuales', 0) + 1
            )
    request.session.modified = True

    resp_med = item_cola.malos_medibles if item_cola else request.session['inspecciones_proceso'][str_id]['malos_medibles']
    resp_vis = item_cola.malos_visuales if item_cola else request.session['inspecciones_proceso'][str_id]['malos_visuales']

    return JsonResponse({
        'status': 'success',
        'categoria': 'MEDIBLE' if es_medible else 'VISUAL',
        'resultado': resultado,
        'malos_medibles': resp_med,
        'malos_visuales': resp_vis,
        'lectura': lectura_nueva
    })


def corregir_lectura_ajax(request):
    """
    Permite corregir una lectura previa por error de dedo.
    Reevalúa el nuevo valor contra los límites de la característica.
    Si una lectura rechazada se convierte en aceptada, descuenta el defecto de los contadores.
    """
    if request.method != 'POST':
        return JsonResponse({'status': 'error', 'message': 'Método no permitido'}, status=405)

    id_principal = request.POST.get('id_principal')
    caracteristica_id = request.POST.get('caracteristica_id')
    pieza_num = request.POST.get('pieza_num')
    lectura_id = request.POST.get('lectura_id')
    nuevo_valor = request.POST.get('nuevo_valor', '').strip()

    if not id_principal or not caracteristica_id or not nuevo_valor:
        return JsonResponse({'status': 'error', 'message': 'Parámetros insuficientes para la corrección.'}, status=400)

    carac = get_object_or_404(tblrec_caracteristicas, pk=caracteristica_id)
    es_medible = (carac.categoria or '').strip().upper() == 'MEDIBLE'

    # Evaluación del nuevo valor corrigiendo posibles errores de dedo
    nuevo_resultado = "aceptada"
    if es_medible:
        try:
            val = float(nuevo_valor)
            if not math.isfinite(val):
                return JsonResponse({'status': 'error', 'message': 'Debe ingresar un valor numérico válido.'}, status=400)
            limite_min = carac.limite_min
            limite_max = carac.limite_max
            if limite_min is None or limite_max is None or not ((limite_min - 1e-9) <= val <= (limite_max + 1e-9)):
                nuevo_resultado = "rechazada"
        except (ValueError, TypeError):
            return JsonResponse({'status': 'error', 'message': 'Debe ingresar un valor numérico válido.'}, status=400)
    else:
        if nuevo_valor.lower() == 'malo':
            nuevo_resultado = "rechazada"

    # Recuperar lecturas
    item_cola = ColaInspeccion.objects.filter(
        Q(material_id=id_principal) | Q(material_id_orig=id_principal)
    ).first()

    lecturas = []
    if item_cola and item_cola.lecturas_detalle:
        lecturas = list(item_cola.lecturas_detalle)
    else:
        str_id = str(id_principal)
        sesion_proc = request.session.get('inspecciones_proceso', {}).get(str_id, {})
        lecturas = list(sesion_proc.get('lecturas_detalle', []))

    # Buscar la lectura a corregir
    lectura_encontrada = None
    for lec in lecturas:
        coincide_id = lectura_id and str(lec.get('id')) == str(lectura_id)
        coincide_pieza = pieza_num and str(lec.get('caracteristica_id')) == str(caracteristica_id) and str(lec.get('pieza_num')) == str(pieza_num)
        if coincide_id or coincide_pieza:
            lectura_encontrada = lec
            break

    resultado_anterior = lectura_encontrada.get('resultado') if lectura_encontrada else 'rechazada'

    if lectura_encontrada:
        lectura_encontrada['valor_capturado'] = nuevo_valor
        lectura_encontrada['resultado'] = nuevo_resultado
        lectura_encontrada['corregido'] = True
        lectura_encontrada['hora_correccion'] = ahora_local().strftime('%H:%M:%S')

    descontado = False
    if resultado_anterior == 'rechazada' and nuevo_resultado == 'aceptada':
        descontado = True
        if item_cola:
            if es_medible:
                item_cola.malos_medibles = max(0, (item_cola.malos_medibles or 0) - 1)
            else:
                item_cola.malos_visuales = max(0, (item_cola.malos_visuales or 0) - 1)
            item_cola.total_defectos = (item_cola.malos_medibles or 0) + (item_cola.malos_visuales or 0)
    elif resultado_anterior == 'aceptada' and nuevo_resultado == 'rechazada':
        if item_cola:
            if es_medible:
                item_cola.malos_medibles = (item_cola.malos_medibles or 0) + 1
            else:
                item_cola.malos_visuales = (item_cola.malos_visuales or 0) + 1
            item_cola.total_defectos = (item_cola.malos_medibles or 0) + (item_cola.malos_visuales or 0)

    if item_cola:
        item_cola.lecturas_detalle = lecturas
        item_cola.save()

    # Actualizar sesión
    str_id = str(id_principal)
    if 'inspecciones_proceso' not in request.session:
        request.session['inspecciones_proceso'] = {}
    if str_id not in request.session['inspecciones_proceso']:
        request.session['inspecciones_proceso'][str_id] = {}

    datos_sesion = request.session['inspecciones_proceso'][str_id]
    datos_sesion['lecturas_detalle'] = lecturas
    if item_cola:
        datos_sesion['malos_medibles'] = item_cola.malos_medibles
        datos_sesion['malos_visuales'] = item_cola.malos_visuales
        datos_sesion['total_defectos'] = item_cola.total_defectos
    else:
        if resultado_anterior == 'rechazada' and nuevo_resultado == 'aceptada':
            if es_medible:
                datos_sesion['malos_medibles'] = max(0, datos_sesion.get('malos_medibles', 0) - 1)
            else:
                datos_sesion['malos_visuales'] = max(0, datos_sesion.get('malos_visuales', 0) - 1)
        elif resultado_anterior == 'aceptada' and nuevo_resultado == 'rechazada':
            if es_medible:
                datos_sesion['malos_medibles'] = datos_sesion.get('malos_medibles', 0) + 1
            else:
                datos_sesion['malos_visuales'] = datos_sesion.get('malos_visuales', 0) + 1
        datos_sesion['total_defectos'] = datos_sesion.get('malos_medibles', 0) + datos_sesion.get('malos_visuales', 0)

    request.session.modified = True

    resp_med = item_cola.malos_medibles if item_cola else datos_sesion.get('malos_medibles', 0)
    resp_vis = item_cola.malos_visuales if item_cola else datos_sesion.get('malos_visuales', 0)

    return JsonResponse({
        'status': 'success',
        'resultado': nuevo_resultado,
        'descontado': descontado,
        'nuevo_valor': nuevo_valor,
        'pieza_num': lectura_encontrada.get('pieza_num') if lectura_encontrada else pieza_num,
        'malos_medibles': resp_med,
        'malos_visuales': resp_vis,
        'mensaje': 'Lectura corregida exitosamente a Conforme.' if nuevo_resultado == 'aceptada' else 'La nueva lectura sigue fuera de tolerancia.'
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
        datos['skiplot_activo'] = False
        datos['skiplot_descartado'] = True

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
        item_cola.lecturas_detalle = []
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


def _persistir_detalles_inspeccion(nuevo_registro, lecturas_detalle, numero_parte):
    """
    Persiste las lecturas individuales de características inspeccionadas en `tblrec_inspecciones`
    vinculadas al `id_registro` recién generado en `tblrec_registros`, incluyendo `proveedor`.
    """
    if not lecturas_detalle or not isinstance(lecturas_detalle, list):
        return

    caracs_map = {
        str(c.id_caracteristica): c
        for c in tblrec_caracteristicas.objects.filter(num_parte_id=numero_parte)
    }

    fecha_reg = timezone.now()
    detalles_a_crear = []
    for lec in lecturas_detalle:
        if not isinstance(lec, dict):
            continue

        carac = caracs_map.get(str(lec.get('caracteristica_id') or ''))
        es_medible = (lec.get('categoria') or '').strip().upper() == 'MEDIBLE'

        lectura_val = None
        if es_medible:
            try:
                lectura_val = float(lec.get('valor_capturado'))
            except (TypeError, ValueError):
                lectura_val = None

        intervalo_ini = carac.limite_min if (es_medible and carac) else None
        intervalo_fin = carac.limite_max if (es_medible and carac) else None

        res_raw = (lec.get('resultado') or '').strip().lower()
        if es_medible:
            estado_det = 'Aceptado' if res_raw == 'aceptada' else 'Rechazado'
        else:
            estado_det = 'BUENO' if res_raw == 'aceptada' else 'MALO'

        pieza = lec.get('pieza_num')
        comp_val = int(pieza) if (pieza is not None and str(pieza).isdigit()) else None
        espec = (lec.get('especificacion') or lec.get('caracteristica_nombre') or '')[:255]

        detalles_a_crear.append(DetalleInspeccion(
            id_registro=nuevo_registro.id_registro,
            lote=nuevo_registro.lote,
            num_parte=nuevo_registro.num_parte,
            proveedor=(nuevo_registro.proveedor or '')[:150] or None,
            componente=comp_val,
            caracteristica=espec,
            lectura=lectura_val,
            intervaloini=intervalo_ini,
            intervalofin=intervalo_fin,
            met_inspeccion=(lec.get('metodo') or (carac.met_inspeccion if carac else '') or '')[:150],
            estado=estado_det,
            fecha_registro=fecha_reg,
            inspector=(nuevo_registro.inspector or '')[:100],
            estado_registro=(nuevo_registro.estado or '')[:50],
            descripcion=(nuevo_registro.descripcion or '')[:500] or None,
        ))

    if detalles_a_crear:
        DetalleInspeccion.objects.bulk_create(detalles_a_crear)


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
    proveedor_post = (request.POST.get('proveedor') or '').strip()

    registro_base = MaterialInspec.objects.filter(pk=id_principal).first()
    if proveedor_post and registro_base and registro_base.Supplier != proveedor_post:
        registro_base.Supplier = proveedor_post
        registro_base.save(update_fields=['Supplier'])

    proveedor_item = proveedor_post or ((registro_base.Supplier or "N/A").strip() if registro_base else 'N/A')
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
    descripcion_final = comentarios[:500] if comentarios else ""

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
    m_med = parse_int_or_none(request.POST.get('muestra_medible')) or datos_sesion.get('muestra_medible') or 0
    m_vis = parse_int_or_none(request.POST.get('muestra_visual')) or datos_sesion.get('muestra_visual') or 0
    if str(estado).strip().upper() == 'RECHAZADO':
        malos_med_cierre = item_cola.malos_medibles if item_cola else datos_sesion.get('malos_medibles', 0)
        malos_vis_cierre = item_cola.malos_visuales if item_cola else datos_sesion.get('malos_visuales', 0)
        metricas_cierre = calcular_metricas_rechazo(malos_med_cierre, m_med, malos_vis_cierre, m_vis, decimales=2)
        ppm_med = f"{metricas_cierre['ppm_medible']:,.2f} PPM"
        ppm_tot = f"{metricas_cierre['ppm_total']:,.2f} PPM"
    else:
        ppm_med = '0.00 PPM'
        ppm_tot = '0.00 PPM'
    # Garantizar fecha de manufactura timezone-aware para evitar RuntimeWarning con USE_TZ=True
    f_manuf = getattr(registro_base, 'DateT', None) or getattr(registro_base, 'Fecha', None) or timezone.now()
    if isinstance(f_manuf, datetime) and timezone.is_naive(f_manuf):
        f_manuf = timezone.make_aware(f_manuf)

    # Sanitizar número de lote preservando caracteres alfanuméricos completos
    lote_capturado = (str(lote).strip() if lote is not None else '')
    if not lote_capturado and item_cola and item_cola.lote_capturado:
        lote_capturado = str(item_cola.lote_capturado).strip()
    lote_final = (lote_capturado[:100] if lote_capturado else '0')
    # Heredar planta del lote en MaterialInspec (10/20) o del perfil del usuario como respaldo
    planta_lote = (
        registro_base.tipo
        if (registro_base and getattr(registro_base, 'tipo', None) in (10, 20))
        else obtener_planta_usuario(user)
    )
    # Conservar el Sub-ID de 6 dígitos de ColaInspeccion/sesión o generar uno nuevo al cerrar
    sub_id_raw = item_cola.id_subitem if (item_cola and item_cola.id_subitem) else None
    if not sub_id_raw and session and hasattr(session, 'get'):
        sub_id_raw = session.get('items_auditados', {}).get(str_id, {}).get('IdSubItem')
    try:
        sub_id_final = int(sub_id_raw) if sub_id_raw is not None else None
    except (ValueError, TypeError):
        sub_id_final = None
    if not sub_id_final or not (100000 <= sub_id_final <= 999999):
        sub_id_final = random.randint(100000, 999999)

    # Insertar en tblrec_registros con campos numéricos sanitizados e información acumulada completa
    try:
        momento_cierre = ahora_local()
        nuevo_registro = RegistroInspeccion.objects.create(
            fecha=momento_cierre.strftime('%Y-%m-%d'),
            hora_inspeccion=momento_cierre.strftime('%H:%M:%S'),
            fecha_manufactura=f_manuf,
            num_or=parse_int_or_none(num_or),
            num_desviacion=parse_int_or_none(num_desviacion),
            num_scar=parse_int_or_none(num_scar),
            descripcion=descripcion_final[:500],
            inspector=inspector_nombre[:50],
            lote=lote_final,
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
            planta=planta_lote,
            sub_id=sub_id_final,
        )

        # Persistir lecturas por característica en tblrec_inspecciones
        lecturas_cierre = (
            list(item_cola.lecturas_detalle)
            if (item_cola and item_cola.lecturas_detalle)
            else list(datos_sesion.get('lecturas_detalle', []))
        )
        _persistir_detalles_inspeccion(nuevo_registro, lecturas_cierre, numero_parte_inspeccionado)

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
                LogEntry.objects.create(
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

    url_reportes = reverse('reportes:listado')
    url_prioridades = reverse('listado_inspeccion:prioridades')
    info_siguiente = obtener_siguiente_lote_cola(request, excluir_id=id_principal)

    messages.success(
        request,
        f"Lote {lote_final} ({numero_parte_inspeccionado}) dictaminado como {nuevo_registro.estado} y guardado exitosamente."
    )

    return JsonResponse({
        'status': 'success',
        'url_redireccion': url_prioridades,
        'url_reportes': url_reportes,
        'url_prioridades': url_prioridades,
        'url_siguiente_lote': info_siguiente['url_siguiente'],
        'hay_siguiente_lote': info_siguiente['hay_siguiente'],
        'siguiente_lote': info_siguiente,
    })


def obtener_siguiente_lote_cola(request, excluir_id=None):
    """
    Determina el siguiente lote pendiente por evaluar siguiendo exactamente
    la misma lógica de prioridades_asignadas_view:
    1. Urgentes (Prioridad == 1) primero.
    2. Orden FIFO por DateT (fecha de recepción).
    Si ya no hay más lotes pendientes, retorna hay_siguiente=False y la URL de prioridades.
    """
    planta_usuario = obtener_planta_usuario(getattr(request, 'user', None))

    qs_cola = ColaInspeccion.objects.filter(
        estado__in=['PENDIENTE', 'EN_PROCESO']
    ).select_related('material')

    candidatos = []
    ids_vistos = set()
    if excluir_id is not None:
        ids_vistos.add(str(excluir_id))

    for item in qs_cola:
        orig = item.material
        id_cand = orig.id if orig else item.material_id_orig
        if not id_cand or str(id_cand) in ids_vistos:
            continue
        if not orig:
            orig = MaterialInspec.objects.filter(pk=id_cand).first()
            if not orig:
                continue
        if orig.tipo is not None and orig.tipo != planta_usuario:
            continue
        ids_vistos.add(str(id_cand))
        candidatos.append({
            'id_principal': id_cand,
            'num_parte': (orig.Item if orig and orig.Item else item.num_parte) or 'N/A',
            'proveedor': (orig.Supplier if orig and orig.Supplier else 'N/A'),
            'cantidad': item.cantidad_confirmada or (orig.qty if orig else 0) or 0,
            'prioridad': orig.Prioridad if (orig and orig.Prioridad) else 2,
            'fecha': orig.DateT if orig else None,
        })

    session = getattr(request, 'session', None)
    if session:
        items_sesion = session.get('items_auditados', {})
        for id_ses, datos_ses in items_sesion.items():
            if str(id_ses) in ids_vistos or not str(id_ses).isdigit():
                continue
            orig = MaterialInspec.objects.filter(pk=int(id_ses), tipo=planta_usuario).first()
            if orig:
                ids_vistos.add(str(id_ses))
                candidatos.append({
                    'id_principal': orig.id,
                    'num_parte': orig.Item or 'N/A',
                    'proveedor': orig.Supplier or 'N/A',
                    'cantidad': datos_ses.get('SubT_Car', orig.qty or 0),
                    'prioridad': orig.Prioridad or 2,
                    'fecha': orig.DateT,
                })

    default_dt = timezone.now()
    candidatos.sort(
        key=lambda x: (0 if x.get('prioridad') == 1 else 1, x.get('fecha') or default_dt)
    )

    url_prioridades = reverse('listado_inspeccion:prioridades')
    if candidatos:
        sig = candidatos[0]
        return {
            'hay_siguiente': True,
            'id_siguiente': sig['id_principal'],
            'num_parte_siguiente': sig['num_parte'],
            'proveedor_siguiente': sig['proveedor'],
            'cantidad_siguiente': sig['cantidad'],
            'es_urgente': sig['prioridad'] == 1,
            'total_restantes': len(candidatos),
            'url_siguiente': reverse('listado_inspeccion:inspeccion', args=[sig['id_principal']]),
            'url_prioridades': url_prioridades,
        }

    return {
        'hay_siguiente': False,
        'id_siguiente': None,
        'num_parte_siguiente': None,
        'proveedor_siguiente': None,
        'cantidad_siguiente': 0,
        'es_urgente': False,
        'total_restantes': 0,
        'url_siguiente': url_prioridades,
        'url_prioridades': url_prioridades,
    }


@login_required(login_url='main:login')
@permiso_modulo_requerido('acceso_listado')
def actualizar_proveedor_lote_ajax(request):
    """
    Actualiza el proveedor seleccionado manualmente por el auditor cuando el proveedor
    del archivo de recepción no coincidía con los proveedores asociados al Número de Parte.
    Recalcula AQL, tamaños de muestra y estado Skip-Lot para el proveedor elegido.
    """
    if request.method != 'POST':
        return JsonResponse({'status': 'error', 'message': 'Método no permitido'}, status=405)

    id_principal = request.POST.get('id_principal')
    proveedor_sel = (request.POST.get('proveedor') or '').strip()

    if not id_principal or not proveedor_sel:
        return JsonResponse({'status': 'error', 'message': 'ID de lote y proveedor son obligatorios.'}, status=400)

    registro_base = MaterialInspec.objects.filter(pk=id_principal).first()
    item_cola = ColaInspeccion.objects.filter(
        Q(material_id=id_principal) | Q(material_id_orig=id_principal)
    ).first()

    if not registro_base and item_cola:
        registro_base = item_cola.material or MaterialInspec.objects.filter(pk=item_cola.material_id_orig).first()

    if not registro_base and not item_cola:
        return JsonResponse({'status': 'error', 'message': 'No se encontró el lote en proceso.'}, status=404)

    if registro_base:
        registro_base.Supplier = proveedor_sel
        registro_base.save(update_fields=['Supplier'])

    num_parte = ((registro_base.Item if registro_base else item_cola.num_parte) or '').strip()
    cantidad_lote = (item_cola.cantidad_confirmada if item_cola and item_cola.cantidad_confirmada else (registro_base.qty if registro_base else 0)) or 0

    partprov = tblrec_partprov.objects.filter(num_parte=num_parte, proveedor=proveedor_sel).first()
    if not partprov:
        partprov = tblrec_partprov.objects.filter(num_parte=num_parte, proveedor__iexact=proveedor_sel).first()

    aql_med = partprov.aql_actual_medible if (partprov and partprov.aql_actual_medible is not None) else (partprov.aql_orig_medible if partprov and partprov.aql_orig_medible is not None else 1.0)
    aql_vis = partprov.aql_actual_visual if (partprov and partprov.aql_actual_visual is not None) else (partprov.aql_orig_visual if partprov and partprov.aql_orig_visual is not None else 1.0)
    muestra_med = obtener_muestra_aql(cantidad_lote, aql_med)
    muestra_vis = obtener_muestra_aql(cantidad_lote, aql_vis)

    session = getattr(request, 'session', None)
    datos_sesion_prov = session.get('inspecciones_proceso', {}).get(str(id_principal), {}) if session is not None else {}
    inspeccion_iniciada_con_avance = _inspeccion_tiene_caracteristicas_analizadas(item_cola, datos_sesion_prov)

    resultado_sk = None
    if partprov and partprov.skip_lot_habilitado:
        from adm_numeros.services_skiplot import evaluar_lote_skiplot
        resultado_sk = evaluar_lote_skiplot(
            partprov,
            cantidad_lote=cantidad_lote,
            inspeccion_iniciada=inspeccion_iniciada_con_avance
        )

    if session is not None:
        inspecciones = session.setdefault('inspecciones_proceso', {})
        str_id = str(id_principal)
        datos_lote = inspecciones.setdefault(str_id, {})
        datos_lote['proveedor_seleccionado'] = proveedor_sel
        datos_lote['muestra_medible'] = muestra_med
        datos_lote['muestra_visual'] = muestra_vis
        if hasattr(session, 'modified'):
            session.modified = True

    return JsonResponse({
        'status': 'success',
        'proveedor': proveedor_sel,
        'aql_medible': aql_med,
        'aql_visual': aql_vis,
        'muestra_medible': muestra_med,
        'muestra_visual': muestra_vis,
        'skiplot': resultado_sk,
    })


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

    # Protección estricta contra Directory Traversal usando commonpath
    try:
        dentro_de_ruta = os.path.commonpath([ruta_base_abs, ruta_absoluta]) == ruta_base_abs
    except ValueError:
        dentro_de_ruta = False

    if not dentro_de_ruta or not os.path.isfile(ruta_absoluta):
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

    datos_sesion_sk = session.get('inspecciones_proceso', {}).get(str(id_principal), {}) if session is not None else {}
    inspeccion_iniciada_con_avance = _inspeccion_tiene_caracteristicas_analizadas(item_cola, datos_sesion_sk)

    from adm_numeros.services_skiplot import evaluar_lote_skiplot
    resultado = evaluar_lote_skiplot(
        partprov,
        cantidad_lote=cantidad_lote,
        inspeccion_iniciada=inspeccion_iniciada_con_avance
    )

    # Persistir en sesión para recuperación ante recargas accidentales (F5)
    if session is not None:
        inspecciones = session.setdefault('inspecciones_proceso', {})
        str_id = str(id_principal)
        datos_lote = inspecciones.setdefault(str_id, {})
        if lote:
            datos_lote['lote'] = lote
        if uom:
            datos_lote['uom'] = uom
        if inspeccion_iniciada_con_avance:
            datos_lote['skiplot_activo'] = False
            datos_lote['skiplot_descartado'] = True
        elif resultado.get('decision') == 'SALTAR':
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

    session = getattr(request, 'session', None)
    datos_sesion_ap = session.get('inspecciones_proceso', {}).get(str(id_principal), {}) if session is not None else {}
    if _inspeccion_tiene_caracteristicas_analizadas(item_cola, datos_sesion_ap):
        return JsonResponse({
            'status': 'error',
            'message': 'Este lote ya inició inspección física con al menos una característica evaluada. Debe concluir la auditoría manual.'
        }, status=400)

    from adm_numeros.services_skiplot import procesar_salteo_automatico
    inspector_nombre = request.user.username if request.user.is_authenticated else 'Sistema Skip-Lot (ISO 2859-3)'

    try:
        procesar_salteo_automatico(
            partprov=partprov,
            material_inspec=registro_base or item_cola,
            lote_str=lote or "0",
            inspector_nombre=inspector_nombre,
            usuario_django=request.user,
            id_material=id_principal,
            uom_str=uom
        )
    except Exception as e:
        logger.exception("Error al registrar salteo Skip-Lot en base de datos")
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

    url_reportes = reverse('reportes:listado')
    url_prioridades = reverse('listado_inspeccion:prioridades')
    info_siguiente = obtener_siguiente_lote_cola(request, excluir_id=id_principal)

    return JsonResponse({
        'status': 'success',
        'message': f'Lote {lote} aprobado y liberado exitosamente.',
        'url_redireccion': url_prioridades,
        'url_reportes': url_reportes,
        'url_prioridades': url_prioridades,
        'url_siguiente_lote': info_siguiente['url_siguiente'],
        'hay_siguiente_lote': info_siguiente['hay_siguiente'],
        'siguiente_lote': info_siguiente,
    })

