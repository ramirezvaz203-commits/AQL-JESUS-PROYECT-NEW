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
^FO0,18^A0N,48,46^FB600,1,0,C^FDMOTORES REYNOSA^FS
^FO0,70^A0N,32,30^FB600,1,0,C^FDCONTROL DE CALIDAD^FS
^FO0,120^A0N,56,58^FB600,1,0,C^FDAPROBADO PARA^FS
^FO40,178^GB520,3,3^FS
^FO0,188^A0N,56,58^FB600,1,0,C^FDPRODUCCION^FS
^FO80,246^GB440,3,3^FS
^FO30,268^GB540,3,3^FS
^FO30,285^A0N,32,28^FDLOTE: {lote}^FS
^FO30,328^A0N,32,28^FD{conteo}^FS
^FO250,285^A0N,32,28^FB320,1,0,R^FDFECHA {fecha_formateada}^FS
^FO250,328^A0N,32,28^FB320,1,0,R^FDFIR-004^FS
^XZ"""
        elif tamano_etiqueta == '2.5x1.5':
            # Tamaño 2.5" x 1.5" (750 x 450 dots @ 300 DPI)
            zpl_individual = f"""^XA
^PW750
^LL450
^FO0,22^A0N,58,56^FB750,1,0,C^FDMOTORES REYNOSA^FS
^FO0,85^A0N,40,38^FB750,1,0,C^FDCONTROL DE CALIDAD^FS
^FO0,145^A0N,68,70^FB750,1,0,C^FDAPROBADO PARA^FS
^FO50,215^GB650,4,4^FS
^FO0,227^A0N,68,70^FB750,1,0,C^FDPRODUCCION^FS
^FO100,297^GB550,4,4^FS
^FO40,323^GB670,3,3^FS
^FO40,344^A0N,38,34^FDLOTE: {lote}^FS
^FO40,395^A0N,38,34^FD{conteo}^FS
^FO300,344^A0N,38,34^FB410,1,0,R^FDFECHA {fecha_formateada}^FS
^FO300,395^A0N,38,34^FB410,1,0,R^FDFIR-004^FS
^XZ"""
        else:
            # Tamaño 80.10 mm de largo x 53.64 mm de ancho (946 x 634 dots @ 300 DPI)
            # Estilo fiel a etiqueta física FIR-004:
            # - Centrado simétrico vertical y horizontal
            # - Letras más grandes, amplias y en negrita (proporción expandida)
            # - Mensaje de aprobación destacado: APROBADO PARA PRODUCCION (92x94 dots)
            # - Encabezado MOTORES REYNOSA (78x76 dots) y CONTROL DE CALIDAD (54x50 dots)
            # - Subrayados calibrados al ancho del texto (grosor 5 dots)
            # - Línea divisoria y distribución inferior: LOTE, Fecha, Conteo y FIR-004 (50x46 dots)
            zpl_individual = f"""^XA
^PW946
^LL634
^FO0,30^A0N,78,76^FB946,1,0,C^FDMOTORES REYNOSA^FS
^FO0,114^A0N,54,50^FB946,1,0,C^FDCONTROL DE CALIDAD^FS
^FO0,202^A0N,92,94^FB946,1,0,C^FDAPROBADO PARA^FS
^FO60,298^GB826,5,5^FS
^FO0,318^A0N,92,94^FB946,1,0,C^FDPRODUCCION^FS
^FO130,414^GB686,5,5^FS
^FO50,450^GB846,4,4^FS
^FO50,478^A0N,50,46^FDLOTE: {lote}^FS
^FO50,550^A0N,50,46^FD{conteo}^FS
^FO400,478^A0N,50,46^FB496,1,0,R^FDFECHA {fecha_formateada}^FS
^FO400,550^A0N,50,46^FB496,1,0,R^FDFIR-004^FS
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

