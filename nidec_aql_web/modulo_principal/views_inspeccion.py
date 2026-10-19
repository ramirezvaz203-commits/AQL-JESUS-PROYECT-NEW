import os
import socket
from datetime import datetime

from django.conf import settings
from django.http import JsonResponse, FileResponse, Http404
from django.shortcuts import render, get_object_or_404
from django.urls import reverse
from django.views.decorators.clickjacking import xframe_options_sameorigin

from listado.models import MaterialInspec
from modulo_principal.models import caracteristicas
from modulo_principal.utils import obtener_muestra_aql, buscar_archivo_dibujo
from registro_inspeccion.models import RegistroInspeccion

def inspeccion_view(request, id_principal):
    # 1. Recuperar la información base del ítem (desde SQL o desde la sesión)
    registro_base = MaterialInspec.objects.filter(id=id_principal).first()
    
    # 2. Identificar el tipo de componente por la inicial del Num_Parte
    num_parte = registro_base.Item if registro_base else "Desconocido"
    # componente_tipo = "Definir lógica..." 
    # Ejemplo: if num_parte.startswith('M'): componente_tipo = 'Motor'
    
    # 3. Obtener la cantidad confirmada previamente por el auditor (desde la sesión)
    # Asumiendo que la guardaste en request.session['items_auditados'] en la Fase 1
    items_sesion = request.session.get('items_auditados', {})
    datos_temporales = items_sesion.get(str(id_principal), {})
    cantidad_lote_raw = datos_temporales.get('SubT_Car', registro_base.qty if registro_base else 0)
    try:
        cantidad_lote_confirmada = int(float(cantidad_lote_raw))
    except (ValueError, TypeError):
        cantidad_lote_confirmada = 0
    
    from django.contrib import messages
    from django.shortcuts import redirect
    
    # 4. Cálculos AQL: Tomar datos de caracteristicas
    proveedor_actual = (registro_base.Supplier or "N/A").strip() if registro_base else "N/A"
    caract_info = caracteristicas.objects.filter(num_parte=num_parte, proveedor=proveedor_actual).first()
    if not caract_info and registro_base:
        caract_info = caracteristicas.objects.filter(num_parte=num_parte, proveedor__iexact=proveedor_actual).first()
    
    if not caract_info or caract_info.aql_actual_medible is None or caract_info.aql_actual_visual is None:
        messages.error(request, f"No se ha encontrado información suficiente de AQL para el número de parte {num_parte} y proveedor {proveedor_actual}.")
        return redirect('registro_inspeccion:listado')
        
    aql_medible_nivel = caract_info.aql_actual_medible
    aql_visual_nivel = caract_info.aql_actual_visual
    
    muestra_medible = obtener_muestra_aql(cantidad_lote_confirmada, aql_medible_nivel)
    muestra_visual = obtener_muestra_aql(cantidad_lote_confirmada, aql_visual_nivel)

    # Obtener el componente (descripción) según número de parte y proveedor
    componente = ""
    if caract_info and caract_info.descripcion:
        componente = caract_info.descripcion
    else:
        caract_desc = caracteristicas.objects.filter(num_parte=num_parte, proveedor=proveedor_actual).exclude(descripcion__isnull=True).exclude(descripcion='').first()
        if not caract_desc:
            caract_desc = caracteristicas.objects.filter(num_parte=num_parte, proveedor__iexact=proveedor_actual).exclude(descripcion__isnull=True).exclude(descripcion='').first()
        if not caract_desc:
            caract_desc = caracteristicas.objects.filter(num_parte=num_parte).exclude(descripcion__isnull=True).exclude(descripcion='').first()
        
        if caract_desc and caract_desc.descripcion:
            componente = caract_desc.descripcion
        else:
            componente = "N/A"

    # 5. Obtener el listado de características medibles y visuales de la base de datos
    caracteristicas_lista = caracteristicas.objects.filter(num_parte=num_parte, proveedor=proveedor_actual).order_by('id_parte')
    if not caracteristicas_lista.exists():
        caracteristicas_lista = caracteristicas.objects.filter(num_parte=num_parte, proveedor__iexact=proveedor_actual).order_by('id_parte')
    if not caracteristicas_lista.exists():
        caracteristicas_lista = caracteristicas.objects.filter(num_parte=num_parte).order_by('id_parte')

    # 6. Preparar todos los datos para inyectarlos en el HTML
    context = {
        'id_principal': id_principal,
        # Datos estáticos a mostrar
        'auditor': 'Usuario Actual', # Reemplazar con request.user.username cuando tengas login
        'num_parte': num_parte,
        'componente': componente,
        'descripcion': componente,
        'cantidad_lote': cantidad_lote_confirmada,
        'fecha_inspeccion': datetime.now().strftime("%m/%d/%Y"),
        'proveedor': proveedor_actual,
        
        # Datos AQL
        'aql_medible': aql_medible_nivel,
        'aql_visual': aql_visual_nivel,
        'muestra_medible': muestra_medible,
        'muestra_visual': muestra_visual,
        
        # Listas para el recuadro de la derecha
        'caracteristicas': caracteristicas_lista,
        
        # Inicialización de contadores
        'malos_medibles': 0,
        'malos_visuales': 0
    }
    
    return render(request, 'modulo_principal/inspeccion.html', context)

def evaluar_medicion_ajax(request):
    """
    Recibe la medición vía AJAX, evalúa si es medible o visual,
    compara contra tolerancias y actualiza los contadores en la sesión.
    """
    if request.method != 'POST':
        return JsonResponse({'status': 'error', 'message': 'Método no permitido'}, status=405)

    caracteristica_id = request.POST.get('caracteristica_id')
    valor_capturado = request.POST.get('valor_capturado') # Lectura del auditor o 'bueno'/'malo'
    id_principal = request.POST.get('id_principal')

    if not caracteristica_id or not str(caracteristica_id).isdigit():
        return JsonResponse({'status': 'error', 'message': 'ID de característica inválido o no proporcionado.'}, status=400)

    # 1. Obtener la característica de la base de datos
    carac = get_object_or_404(caracteristicas, pk=caracteristica_id)

    # 2. Identificar si es MEDIBLE o VISUAL
    es_medible = carac.categoria.upper() == 'MEDIBLE'
    
    resultado = "aceptada"
    
    if es_medible:
        try:
            val = float(valor_capturado)
            # Ejemplo de validación: Rango entre (menos) y (mas) o valor nominal + tolerancia
            # Ajusta esta lógica según cómo guardes tus límites en tu BD de SQL Server
            limite_min = -float(carac.menos) if carac.menos else 0.0
            limite_max = float(carac.mas) if carac.mas else 0.0
            
            # Validación simple de ejemplo (Valor dentro de tolerancia)
            if not (limite_min <= val <= limite_max):
                resultado = "rechazada"
        except ValueError:
            resultado = "rechazada"
    else:
        # Característica VISUAL ('bueno' o 'malo')
        if str(valor_capturado).lower() == 'malo':
            resultado = "rechazada"

    # 3. Actualizar contadores de componentes malos en la sesión temporal
    if 'inspecciones_proceso' not in request.session:
        request.session['inspecciones_proceso'] = {}
    
    if str(id_principal) not in request.session['inspecciones_proceso']:
        request.session['inspecciones_proceso'][str(id_principal)] = {
            'malos_medibles': 0,
            'malos_visuales': 0
        }

    if resultado == "rechazada":
        if es_medible:
            request.session['inspecciones_proceso'][str(id_principal)]['malos_medibles'] += 1
        else:
            request.session['inspecciones_proceso'][str(id_principal)]['malos_visuales'] += 1
        
        request.session.modified = True

    # 4. Retornar respuesta JSON para el JavaScript
    return JsonResponse({
        'status': 'success',
        'categoria': 'MEDIBLE' if es_medible else 'VISUAL',
        'resultado': resultado,
        'malos_medibles': request.session['inspecciones_proceso'][str(id_principal)]['malos_medibles'],
        'malos_visuales': request.session['inspecciones_proceso'][str(id_principal)]['malos_visuales']
    })

@xframe_options_sameorigin
def panel_medicion_frame_view(request):
    """
    Renderiza el iframe verde para capturar lecturas numéricas.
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
    return render(request, 'modulo_principal/mediciones.html', context)

@xframe_options_sameorigin
def panel_visual_frame_view(request):
    """
    Renderiza el iframe azul oscuro para capturar GO/NO GO.
    """
    context = {
        'id_caract': request.GET.get('id_caract', ''),
        'id_principal': request.GET.get('id_principal', ''),
        'nombre': request.GET.get('nombre', '---'),
        'muestra': request.GET.get('muestra', '1')
    }
    return render(request, 'modulo_principal/visuales.html', context)

def dictamen_final_ajax(request):
    """
    Evalúa el total de componentes malos en la sesión 
    y emite el veredicto definitivo del lote.
    """
    if request.method != 'POST':
        return JsonResponse({'status': 'error', 'message': 'Método no permitido'}, status=405)

    id_principal = request.POST.get('id_principal')
    
    # Leemos los datos temporales de la sesión
    inspecciones = request.session.get('inspecciones_proceso', {})
    datos_lote = inspecciones.get(str(id_principal), {'malos_medibles': 0, 'malos_visuales': 0})
    
    total_malos = datos_lote['malos_medibles'] + datos_lote['malos_visuales']
    
    # REGLA DE NEGOCIO ESTRICTA: > 0 es Rechazado
    estado = "RECHAZADO" if total_malos > 0 else "ACEPTADO"
    
    return JsonResponse({
        'status': 'success', 
        'veredicto': estado, 
        'total_defectos': total_malos,
        'malos_medibles': datos_lote['malos_medibles'],
        'malos_visuales': datos_lote['malos_visuales']
    })

def guardar_cierre_lote_ajax(request):
    """
    Guarda el veredicto final en tblrec_registros y limpia la memoria temporal
    para que desaparezca del módulo de prioridades.
    """
    if request.method != 'POST':
        return JsonResponse({'status': 'error', 'message': 'Método no permitido'}, status=405)

    id_principal = request.POST.get('id_principal')
    lote = request.POST.get('lote')
    estado = request.POST.get('estado') # Vendrá como ACEPTADO o RECHAZADO
    num_or = request.POST.get('num_or', '')
    num_scar = request.POST.get('num_scar', '')
    num_desviacion = request.POST.get('num_desviacion', '')

    # 1. Recuperamos los datos base y el total de rechazos de la sesión
    inspecciones = request.session.get('inspecciones_proceso', {})
    datos_lote = inspecciones.get(str(id_principal), {})
    rechazos_totales = datos_lote.get('malos_medibles', 0) + datos_lote.get('malos_visuales', 0)

    registro_base = MaterialInspec.objects.filter(pk=id_principal).first()
    proveedor_item = (registro_base.Supplier or "N/A").strip() if registro_base else 'N/A'
    numero_parte_inspeccionado = registro_base.Item if registro_base else 'Desconocido'

    # Obtener componente según número de parte y proveedor
    caract = caracteristicas.objects.filter(num_parte=numero_parte_inspeccionado, proveedor=proveedor_item).exclude(descripcion__isnull=True).exclude(descripcion='').first()
    if not caract:
        caract = caracteristicas.objects.filter(num_parte=numero_parte_inspeccionado, proveedor__iexact=proveedor_item).exclude(descripcion__isnull=True).exclude(descripcion='').first()
    if not caract:
        caract = caracteristicas.objects.filter(num_parte=numero_parte_inspeccionado).exclude(descripcion__isnull=True).exclude(descripcion='').first()
    componente_item = caract.descripcion if (caract and caract.descripcion) else 'N/A'
    descripcion_item = ''

    # 2. INSERTAMOS EN LA TABLA FINAL (tblrec_registros)
    RegistroInspeccion.objects.create(
        fecha=datetime.now().strftime('%Y-%m-%d'),
        hora_inspeccion=datetime.now().strftime('%H:%M:%S'),
        num_or=num_or,
        num_desviacion=num_desviacion,
        num_scar=num_scar,
        descripcion=descripcion_item,
        inspector='Auditor', # Cámbialo a request.user.username si ya tienes login
        lote=lote,
        proveedor=proveedor_item,
        componente=componente_item,
        estado=estado,
        num_parte=numero_parte_inspeccionado
    )

    # 3. ELIMINAMOS EL ÍTEM DE LA SESIÓN PARA OCULTARLO DE PRIORIDADES
    if 'items_auditados' in request.session and str(id_principal) in request.session['items_auditados']:
        del request.session['items_auditados'][str(id_principal)]
        
    if 'inspecciones_proceso' in request.session and str(id_principal) in request.session['inspecciones_proceso']:
        del request.session['inspecciones_proceso'][str(id_principal)]
        
    request.session.modified = True # Obligatorio para guardar la eliminación
    
    # Le enviamos la ruta de la nueva página (listado) para que JS redirija
    url_nueva_pagina = reverse('registro_inspeccion:listado')

    return JsonResponse({'status': 'success', 'url_redireccion': url_nueva_pagina})

def buscar_dibujo_ajax(request):
    """
    Busca si existe el dibujo PDF según el número de parte (usando lógica LIKE flexible)
    y retorna la URL para abrirlo o un mensaje de error si no se encuentra.
    """
    num_parte = request.GET.get('num_parte', '').strip()
    if not num_parte:
        return JsonResponse({'status': 'error', 'message': 'No se pudo identificar el numero de parte'})

    ruta_dibujos = getattr(settings, 'RUTA_DIBUJOS', '')

    # Soporte para URL web si la configuración es un enlace HTTP(S)
    if ruta_dibujos and ruta_dibujos.startswith(('http://', 'https://')):
        url_destino = f"{ruta_dibujos.rstrip('/')}/{num_parte}.pdf"
        return JsonResponse({'status': 'success', 'url': url_destino})

    # Si es ruta de red UNC o directorio local de archivos
    archivo_relativo = buscar_archivo_dibujo(num_parte, ruta_dibujos)

    if archivo_relativo:
        archivo_url = archivo_relativo.replace('\\', '/')
        url_pdf = reverse('modulo_principal:ver_dibujo') + f"?archivo={archivo_url}"
        return JsonResponse({'status': 'success', 'url': url_pdf, 'archivo': archivo_relativo})
    else:
        return JsonResponse({'status': 'error', 'message': 'No se pudo identificar el numero de parte'})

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

    # Seguridad contra Directory Traversal
    if not ruta_absoluta.startswith(ruta_base_abs) or not os.path.exists(ruta_absoluta):
        raise Http404("Archivo de dibujo no encontrado")

    try:
        response = FileResponse(open(ruta_absoluta, 'rb'), content_type='application/pdf')
        response['Content-Disposition'] = f'inline; filename="{os.path.basename(ruta_absoluta)}"'
        return response
    except Exception as e:
        raise Http404(f"Error al abrir el archivo de dibujo: {e}")


def enviar_etiqueta_zebra(ip, zpl_codigo, puerto=9100):
    """
    Envía un código ZPL a la impresora Zebra mediante un socket TCP (puerto 9100).
    """
    try:
        with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
            s.settimeout(5)  # Espera máxima de 5 segundos
            s.connect((ip, puerto))
            s.sendall(zpl_codigo.encode('utf-8'))
        return True, "Etiqueta enviada correctamente a la impresora."
    except socket.timeout:
        return False, f"Tiempo de espera agotado al conectar con la impresora ({ip}:{puerto}). Verifique que esté encendida y conectada a la red."
    except ConnectionRefusedError:
        return False, f"Conexión rechazada en el puerto {puerto} de la impresora ({ip})."
    except Exception as e:
        return False, f"Error al conectar con la impresora: {str(e)}"


def imprimir_etiqueta_ajax(request):
    """
    Genera el formato ZPL para la etiqueta de liberación FIR-004
    y lo envía vía socket a la impresora Zebra.
    """
    if request.method != 'POST':
        return JsonResponse({'status': 'error', 'message': 'Método no permitido'}, status=405)

    lote = request.POST.get('lote', '').strip()
    if not lote:
        return JsonResponse({'status': 'error', 'message': 'No se proporcionó un número de lote válido.'})

    try:
        cantidad = int(request.POST.get('cantidad', 1))
        if cantidad < 1:
            cantidad = 1
        elif cantidad > 99:
            cantidad = 99
    except (ValueError, TypeError):
        cantidad = 1

    ip_impresora = getattr(settings, 'IP_IMPRESORA_ZEBRA', '10.112.137.70')
    puerto_impresora = getattr(settings, 'PUERTO_IMPRESORA_ZEBRA', 9100)
    tamano_etiqueta = getattr(settings, 'TAMANO_ETIQUETA_ZEBRA', '2.5x1.5')

    # Formato de fecha según Excel y etiqueta física: M/D/YY (ej: 6/22/26 o 7/09/26)
    ahora = datetime.now()
    fecha_formateada = f"{ahora.month}/{ahora.strftime('%d/%y')}"

    # Código ZPL calibrado a 300 DPI según formato FIR-004 y Excel
    if tamano_etiqueta == '2x1.25':
        # Tamaño 2.0" x 1.25" (600 x 375 dots @ 300 DPI)
        zpl_codigo = f"""^XA
^PW600
^LL375
^FO20,15^GB560,345,3^FS
^FO0,40^A0N,40,36^FB600,1,0,C^FDMOTORES REYNOSA^FS
^FO0,90^A0N,28,24^FB600,1,0,C^FDCONTROL DE CALIDAD^FS
^FO0,135^A0N,42,38^FB600,1,0,C^FDAPROBACION PARA^FS
^FO0,180^A0N,44,40^FB600,1,0,C^FDPRODUCCION^FS
^FO35,305^A0N,30,28^FDLOTE: {lote}^FS
^FO330,265^A0N,30,28^FB230,1,0,R^FDFECHA {fecha_formateada}^FS
^FO330,305^A0N,26,24^FB230,1,0,R^FDFIR-004^FS
^PQ{cantidad}
^XZ
"""
    else:
        # Tamaño 2.5" x 1.5" (750 x 450 dots @ 300 DPI) - Según muestra 'tamaño de etiqueta' del Excel
        zpl_codigo = f"""^XA
^PW750
^LL450
^FO25,20^GB700,410,3^FS
^FO0,45^A0N,46,42^FB750,1,0,C^FDMOTORES REYNOSA^FS
^FO0,105^A0N,32,28^FB750,1,0,C^FDCONTROL DE CALIDAD^FS
^FO0,160^A0N,48,44^FB750,1,0,C^FDAPROBACION PARA^FS
^FO0,215^A0N,50,46^FB750,1,0,C^FDPRODUCCION^FS
^FO50,360^A0N,34,32^FDLOTE: {lote}^FS
^FO420,310^A0N,34,32^FB280,1,0,R^FDFECHA {fecha_formateada}^FS
^FO420,360^A0N,30,28^FB280,1,0,R^FDFIR-004^FS
^PQ{cantidad}
^XZ
"""

    exito, mensaje = enviar_etiqueta_zebra(ip_impresora, zpl_codigo, puerto_impresora)

    if exito:
        return JsonResponse({
            'status': 'success',
            'message': f"{cantidad} etiqueta(s) enviada(s) correctamente a la impresora ({ip_impresora})."
        })
    else:
        return JsonResponse({
            'status': 'error',
            'message': mensaje
        })
