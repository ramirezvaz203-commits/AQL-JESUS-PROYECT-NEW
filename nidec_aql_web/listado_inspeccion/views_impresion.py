"""
=============================================================================
VISTAS Y SERVICIOS: IMPRESIÓN ZEBRA ZPL - NIDEC AQL
Módulo aislado para generación y envío de etiquetas de liberación FIR-004
vía socket TCP/IP directo a impresoras industriales Zebra.
=============================================================================
"""

import logging
import math
import os
import socket
from datetime import datetime
from django.conf import settings
from django.http import JsonResponse

from nidec_aql_web.timezone_utils import ahora_local

try:
    from PIL import Image, ImageDraw, ImageFont
    HAS_PIL = True
except ImportError:
    HAS_PIL = False

logger = logging.getLogger(__name__)


def obtener_fuente_calibri(tamano, bold=False):
    """
    Obtiene la fuente Calibri del sistema Windows si está disponible.
    """
    if not HAS_PIL:
        return None
    windir = os.environ.get('WINDIR', r'C:\Windows')
    nombre_fuente = 'calibrib.ttf' if bold else 'calibri.ttf'
    ruta = os.path.join(windir, 'Fonts', nombre_fuente)
    if os.path.exists(ruta):
        try:
            return ImageFont.truetype(ruta, tamano)
        except Exception:
            pass
    return ImageFont.load_default()


def dibujar_texto_extendido(im, xy, text, font, escala_x=1.25, fill=0, anchor='mt'):
    """
    Dibuja texto aplicando escala anamórfica horizontal (estiramiento del ancho),
    centrando ópticamente según los píxeles reales de tinta para una simetría perfecta,
    y retornando la tupla del bounding box (x0, y0, x1, y1) exacto de la tinta.
    """
    dummy = ImageDraw.Draw(Image.new('L', (1, 1), 255))
    bbox = dummy.textbbox((0, 0), text, font=font)
    w = max(1, bbox[2] - bbox[0])
    h = max(1, bbox[3] - bbox[1])

    txt_im = Image.new('L', (w, h), 255)
    d_txt = ImageDraw.Draw(txt_im)
    d_txt.text((-bbox[0], -bbox[1]), text, font=font, fill=fill)

    nuevo_w = int(w * escala_x)
    resized = txt_im.resize((nuevo_w, h), resample=Image.Resampling.BILINEAR)
    binarized = resized.point(lambda p: 0 if p < 160 else 255, mode='1')

    # Centrado óptico de tinta para simetría bilateral al píxel exacto
    inv = Image.eval(binarized, lambda p: 255 if p == 0 else 0)
    ink = inv.getbbox()
    if ink:
        ink_w = ink[2] - ink[0]
        pos_x = xy[0] - ink[0] - (ink_w // 2) if anchor == 'mt' else xy[0]
        pos_y = xy[1]
        im.paste(binarized, (pos_x, pos_y))
        return (pos_x + ink[0], pos_y + ink[1], pos_x + ink[2], pos_y + ink[3])
    else:
        pos_x = xy[0] - nuevo_w // 2 if anchor == 'mt' else xy[0]
        pos_y = xy[1]
        im.paste(binarized, (pos_x, pos_y))
        return (pos_x, pos_y, pos_x + nuevo_w, pos_y + h)


def generar_zpl_grafico_calibri(lote, fecha_formateada, conteo, width=900, height=592):
    """
    Dibuja la etiqueta FIR-004 en memoria usando la tipografía oficial Calibri (Cuerpo)
    y retorna el comando ZPL completo con el bloque gráfico ^GFA de alta resolución (300 DPI).
    """
    if not HAS_PIL:
        raise ImportError("El módulo 'Pillow' (PIL) no está instalado en el entorno de Python actual.")

    im = Image.new('1', (width, height), 1)  # 1-bit monocromático (1=blanco, 0=negro)
    d = ImageDraw.Draw(im)

    font_head = obtener_fuente_calibri(65, bold=True)
    font_sub = obtener_fuente_calibri(46, bold=True)
    font_bold = obtener_fuente_calibri(70, bold=True)
    font_prov_lbl = obtener_fuente_calibri(30, bold=True)
    font_prov_val = obtener_fuente_calibri(42, bold=True)
    font_meta = obtener_fuente_calibri(42, bold=True)
    font_conteo = obtener_fuente_calibri(42, bold=True)

    center_x = width // 2
    # Márgenes físicos: 0.8 cm lados (94 dots), 0.85 cm arriba (100 dots), 0.52 cm abajo (61 dots) @ 300 DPI
    margin_x = round(0.8 * 300 / 2.54)   # 94 dots (0.8 cm)
    top_y = round(0.8 * 300 / 2.54)     # 100 dots (0.85 cm)
    margin_left = margin_x
    margin_right = width - margin_x

    # Escala horizontal para ensanchar las letras del encabezado y aprobación (Método 1)
    escala_ancho = 1.25

    # 1. MOTORES  REYNOSA (65 pt extendido a 125% ancho)
    bbox_mot = dibujar_texto_extendido(im, (center_x, top_y), 'MOTORES  REYNOSA', font_head, escala_x=escala_ancho, anchor='mt')

    # 2. CONTROL DE CALIDAD (46 pt extendido a 125% ancho)
    y_sub = bbox_mot[3] + 18
    bbox_sub = dibujar_texto_extendido(im, (center_x, y_sub), 'CONTROL DE CALIDAD', font_sub, escala_x=escala_ancho, anchor='mt')

    # 3. APROBADO PARA + Subrayado exacto (70 pt extendido a 125% ancho)
    y_aprob = bbox_sub[3] + 20
    text_aprob = 'APROBADO PARA'
    bbox_aprob = dibujar_texto_extendido(im, (center_x, y_aprob), text_aprob, font_bold, escala_x=escala_ancho, anchor='mt')
    d.line([(bbox_aprob[0], bbox_aprob[3] + 4), (bbox_aprob[2], bbox_aprob[3] + 4)], fill=0, width=4)
    bottom_aprob = bbox_aprob[3] + 8

    # 4. PRODUCCION + Subrayado exacto (70 pt extendido a 125% ancho)
    y_prod = bottom_aprob + 30
    text_prod = 'PRODUCCION'
    bbox_prod = dibujar_texto_extendido(im, (center_x, y_prod), text_prod, font_bold, escala_x=escala_ancho, anchor='mt')
    d.line([(bbox_prod[0], bbox_prod[3] + 4), (bbox_prod[2], bbox_prod[3] + 4)], fill=0, width=4)
    bottom_prod = bbox_prod[3] + 8

    # 5. FECHA / LOTE PROVEEDOR
    y_prov_lbl = bottom_prod + 16
    d.text((margin_left, y_prov_lbl), 'FECHA / LOTE PROVEEDOR', font=font_prov_lbl, fill=0)
    bbox_prov_lbl = d.textbbox((margin_left, y_prov_lbl), 'FECHA / LOTE PROVEEDOR', font=font_prov_lbl)

    y_prov_val = bbox_prov_lbl[3] + 4
    prov_val = f'{fecha_formateada} / {lote}'
    bbox_prov = d.textbbox((margin_left, y_prov_val), prov_val, font=font_prov_val)
    d.text((margin_left, y_prov_val), prov_val, font=font_prov_val, fill=0)
    d.line([(bbox_prov[0], bbox_prov[3] + 3), (bbox_prov[2] + 8, bbox_prov[3] + 3)], fill=0, width=3)
    bottom_prov = bbox_prov[3] + 6

    # 6. LOTE: {lote} y FECHA {fecha_formateada}
    y_meta = bottom_prov + 16
    d.text((margin_left, y_meta), f'LOTE: {lote}', font=font_meta, fill=0)
    d.text((margin_right, y_meta), f'FECHA {fecha_formateada}', font=font_meta, fill=0, anchor='ra')
    bbox_meta = d.textbbox((margin_left, y_meta), f'LOTE: {lote}', font=font_meta)

    # 7. Línea divisoria horizontal continua
    y_line = bbox_meta[3] + 12
    d.line([(margin_left, y_line), (margin_right, y_line)], fill=0, width=3)

    # 8. Conteo y FIR-004 (finaliza exactamente con 0.52 cm de margen inferior)
    y_foot = y_line + 30
    d.text((margin_left + 40, y_foot), conteo, font=font_conteo, fill=0)
    bbox_fecha = d.textbbox((margin_right, y_meta), f'FECHA {fecha_formateada}', font=font_meta, anchor='ra')
    center_fecha = (bbox_fecha[0] + bbox_fecha[2]) // 2
    d.text((center_fecha, y_foot), 'FIR-004', font=font_meta, fill=0, anchor='mt')

    # Conversión a formato ZPL ^GFA (Hexadecimal 1-bit)
    bytes_per_row = math.ceil(width / 8)
    total_bytes = bytes_per_row * height
    raw_data = im.tobytes()
    inverted = bytes(~b & 0xFF for b in raw_data)
    hex_data = inverted.hex().upper()

    return f"""^XA
^PW{width}
^LL{height}
^FO0,0^GFA,{total_bytes},{total_bytes},{bytes_per_row},{hex_data}^FS
^XZ"""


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
        logger.error(f"Error al conectar con la impresora: {e}")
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
    tamano_etiqueta = getattr(settings, 'TAMANO_ETIQUETA_ZEBRA', '76x50')

    # Utilizar hora local de planta (America/Monterrey) para la fecha impresa en la etiqueta
    ahora = ahora_local()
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
        elif tamano_etiqueta == '80x54':
            # Tamaño 80.10 mm de ancho x 53.64 mm de largo (946 x 634 dots @ 300 DPI)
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
        else:
            # Tamaño 76.14 mm de ancho x 50.15 mm de largo (900 x 592 dots @ 300 DPI)
            # Renderizado fiel con tipografía oficial Calibri (Cuerpo) vía gráficos nativos ZPL ^GFA
            try:
                zpl_individual = generar_zpl_grafico_calibri(lote, fecha_formateada, conteo, width=900, height=592)
            except Exception as e:
                # Fallback nativo ZPL en caso de excepción en renderizado gráfico
                logger.warning(f"Fallback a ZPL nativo para etiqueta: {e}")
                prov_text = f"{fecha_formateada} / {lote}"
                ancho_sub_prov = max(250, int(len(prov_text) * 14.2) + 8)
                zpl_individual = f"""^XA
^PW900
^LL592

^FO12,30^A0N,64,60^FB900,1,0,C^FDMOTORES  REYNOSA^FS
^FO12,96^A0N,44,40^FB900,1,0,C^FDCONTROL DE CALIDAD^FS

^FO12,156^A0N,76,72^FB900,1,0,C^FDAPROBADO PARA^FS
^FO194,228^GB520,4,4^FS

^FO12,242^A0N,76,72^FB900,1,0,C^FDPRODUCCION^FS
^FO258,314^GB390,4,4^FS

^FO60,350^A0N,28,26^FDFECHA / LOTE PROVEEDOR^FS
^FO60,384^A0N,38,34^FD{prov_text}^FS
^FO60,424^GB{ancho_sub_prov},3,3^FS

^FO60,448^A0N,40,36^FDLOTE: {lote}^FS
^FO480,448^A0N,40,36^FB360,1,0,R^FDFECHA {fecha_formateada}^FS

^FO50,490^GB800,3,3^FS

^FO100,510^A0N,36,32^FD{conteo}^FS
^FO550,510^A0N,42,38^FB290,1,0,C^FDFIR-004^FS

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

