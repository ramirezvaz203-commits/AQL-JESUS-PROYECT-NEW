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
    tamano_etiqueta = getattr(settings, 'TAMANO_ETIQUETA_ZEBRA', '80x54')

    ahora = datetime.now()
    fecha_formateada = f"{ahora.month}/{ahora.strftime('%d/%y')}"

    # Generar etiquetas individuales con conteo "n  de n"
    zpl_etiquetas = []
    for i in range(1, cantidad + 1):
        conteo = f"{i}  de {cantidad}"

        if tamano_etiqueta == '2x1.25':
            # Tamaño 2.0" x 1.25" (600 x 375 dots @ 300 DPI)
            zpl_individual = f"""^XA
^PW600
^LL375
^FO20,15^GB560,345,3^FS
^FO0,35^A0N,38,34^FB600,1,0,C^FDMOTORES REYNOSA^FS
^FO0,80^A0N,26,22^FB600,1,0,C^FDCONTROL DE CALIDAD^FS
^FO0,120^A0N,40,36^FB600,1,0,C^FDAPROBADO PARA^FS
^FO0,165^A0N,42,38^FB600,1,0,C^FDPRODUCCION^FS
^FO35,260^A0N,28,26^FDLOTE: {lote}^FS
^FO330,260^A0N,28,26^FB230,1,0,R^FDFECHA {fecha_formateada}^FS
^FO0,315^A0N,30,28^FB600,1,0,C^FD{conteo}^FS
^FO330,320^A0N,24,22^FB230,1,0,R^FDFIR-004^FS
^XZ"""
        elif tamano_etiqueta == '2.5x1.5':
            # Tamaño 2.5" x 1.5" (750 x 450 dots @ 300 DPI)
            zpl_individual = f"""^XA
^PW750
^LL450
^FO25,20^GB700,410,3^FS
^FO0,45^A0N,46,42^FB750,1,0,C^FDMOTORES REYNOSA^FS
^FO0,100^A0N,32,28^FB750,1,0,C^FDCONTROL DE CALIDAD^FS
^FO0,150^A0N,48,44^FB750,1,0,C^FDAPROBADO PARA^FS
^FO0,205^A0N,50,46^FB750,1,0,C^FDPRODUCCION^FS
^FO50,305^A0N,34,32^FDLOTE: {lote}^FS
^FO420,305^A0N,34,32^FB280,1,0,R^FDFECHA {fecha_formateada}^FS
^FO0,380^A0N,36,34^FB750,1,0,C^FD{conteo}^FS
^FO420,385^A0N,28,26^FB280,1,0,R^FDFIR-004^FS
^XZ"""
        else:
            # Tamaño 80.10 mm de largo x 53.64 mm de ancho (946 x 634 dots @ 300 DPI)
            zpl_individual = f"""^XA
^PW946
^LL634
^FO30,25^GB886,584,4^FS
^FO0,65^A0N,56,52^FB946,1,0,C^FDMOTORES REYNOSA^FS
^FO0,145^A0N,38,34^FB946,1,0,C^FDCONTROL DE CALIDAD^FS
^FO0,215^A0N,58,54^FB946,1,0,C^FDAPROBADO PARA^FS
^FO0,290^A0N,62,58^FB946,1,0,C^FDPRODUCCION^FS
^FO60,410^A0N,44,40^FDLOTE: {lote}^FS
^FO520,410^A0N,44,40^FB366,1,0,R^FDFECHA {fecha_formateada}^FS
^FO0,510^A0N,46,42^FB946,1,0,C^FD{conteo}^FS
^FO520,515^A0N,34,30^FB366,1,0,R^FDFIR-004^FS
^XZ"""

        zpl_etiquetas.append(zpl_individual)

    zpl_codigo = "\n".join(zpl_etiquetas)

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

