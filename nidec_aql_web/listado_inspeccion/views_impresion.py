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
        return False, "Tiempo de espera agotado al conectar con la impresora. Verifique que esté encendida y conectada a la red."
    except ConnectionRefusedError:
        return False, "Conexión rechazada por la impresora. Verifique la conexión de red."
    except Exception as e:
        import logging
        logging.getLogger(__name__).error(f"Error al conectar con la impresora: {e}")
        return False, "Error al conectar con la impresora. Verifique que esté encendida y conectada a la red."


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
    fecha_formateada = f"{ahora.month}/{ahora.day}/{ahora.year}"

    # Generar etiquetas individuales con conteo "n  de n"
    zpl_etiquetas = []
    for i in range(1, cantidad + 1):
        conteo = f"{i}  de {cantidad}"

        if tamano_etiqueta == '2x1.25':
            # Tamaño 2.0" x 1.25" (600 x 375 dots @ 300 DPI)
            zpl_individual = f"""^XA
^PW600
^LL375
^FO0,14^A0N,44,42^FB600,1,0,C^FDMOTORES REYNOSA^FS
^FO0,62^A0N,30,28^FB600,1,0,C^FDCONTROL DE CALIDAD^FS
^FO30,102^GB540,150,5^FS
^FO0,116^A0N,60,62^FB600,1,0,C^FDAPROBADO PARA^FS
^FO0,182^A0N,60,62^FB600,1,0,C^FDPRODUCCION^FS
^FO30,270^GB540,3,3^FS
^FO30,294^A0N,28,24^FDLOTE: {lote}^FS
^FO30,334^A0N,28,24^FD{conteo}^FS
^FO200,294^A0N,28,24^FB370,1,0,R^FDFECHA {fecha_formateada}^FS
^FO200,334^A0N,28,24^FB370,1,0,R^FDFIR-004^FS
^XZ"""
        elif tamano_etiqueta == '2.5x1.5':
            # Tamaño 2.5" x 1.5" (750 x 450 dots @ 300 DPI)
            zpl_individual = f"""^XA
^PW750
^LL450
^FO0,18^A0N,56,54^FB750,1,0,C^FDMOTORES REYNOSA^FS
^FO0,78^A0N,38,36^FB750,1,0,C^FDCONTROL DE CALIDAD^FS
^FO35,128^GB680,180,6^FS
^FO0,145^A0N,74,76^FB750,1,0,C^FDAPROBADO PARA^FS
^FO0,227^A0N,74,76^FB750,1,0,C^FDPRODUCCION^FS
^FO35,325^GB680,3,3^FS
^FO35,352^A0N,34,30^FDLOTE: {lote}^FS
^FO35,402^A0N,34,30^FD{conteo}^FS
^FO250,352^A0N,34,30^FB465,1,0,R^FDFECHA {fecha_formateada}^FS
^FO250,402^A0N,34,30^FB465,1,0,R^FDFIR-004^FS
^XZ"""
        else:
            # Tamaño 80.10 mm de largo x 53.64 mm de ancho (946 x 634 dots @ 300 DPI)
            # Estilo fiel a etiqueta física FIR-004:
            # - Mensaje de aprobación destacado dentro de un rectángulo de borde grueso (8 dots): APROBADO PARA PRODUCCION (102x102 dots)
            # - Encabezado MOTORES REYNOSA (76x74 dots) y CONTROL DE CALIDAD (52x48 dots)
            # - Subrayados eliminados según solicitud
            # - Línea divisoria y pie con fuente reducida -2 pt (44x40 dots) reposicionado más abajo: LOTE, Conteo, Fecha y FIR-004
            zpl_individual = f"""^XA
^PW946
^LL634
^FO0,24^A0N,76,74^FB946,1,0,C^FDMOTORES REYNOSA^FS
^FO0,105^A0N,52,48^FB946,1,0,C^FDCONTROL DE CALIDAD^FS
^FO45,168^GB856,256,8^FS
^FO0,192^A0N,102,102^FB946,1,0,C^FDAPROBADO PARA^FS
^FO0,302^A0N,102,102^FB946,1,0,C^FDPRODUCCION^FS
^FO45,455^GB856,4,4^FS
^FO45,492^A0N,44,40^FDLOTE: {lote}^FS
^FO45,558^A0N,44,40^FD{conteo}^FS
^FO400,492^A0N,44,40^FB501,1,0,R^FDFECHA {fecha_formateada}^FS
^FO400,558^A0N,44,40^FB501,1,0,R^FDFIR-004^FS
^XZ"""

        zpl_etiquetas.append(zpl_individual)

    zpl_codigo = "\n".join(zpl_etiquetas)

    exito, mensaje = enviar_etiqueta_zebra(ip_impresora, zpl_codigo, puerto_impresora)

    if exito:
        mensaje_exito = (
            "Etiqueta enviada correctamente a la impresora."
            if cantidad == 1
            else f"{cantidad} etiquetas enviadas correctamente a la impresora."
        )
        return JsonResponse({
            'status': 'success',
            'message': mensaje_exito
        })
    else:
        return JsonResponse({
            'status': 'error',
            'message': mensaje
        })

