"""
=============================================================================
VISTAS Y SERVICIOS: IMPRESIÓN ZEBRA ZPL - NIDEC AQL
Módulo aislado para generación y envío de etiquetas de liberación FIR-004
vía socket TCP/IP directo a impresoras industriales Zebra.
=============================================================================
"""

import socket
from datetime import datetime
from django.conf import settings
from django.http import JsonResponse


def enviar_etiqueta_zebra(ip, zpl_codigo, puerto=9100):
    """
    Envía un código ZPL a la impresora Zebra mediante un socket TCP (puerto 9100).
    """
    try:
        with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
            s.settimeout(5)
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

    ahora = datetime.now()
    fecha_formateada = f"{ahora.month}/{ahora.strftime('%d/%y')}"

    if tamano_etiqueta == '2x1.25':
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

