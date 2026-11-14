"""
Utilidades para el formato FIR-001 ("RECHAZADO NO USAR"):
- Normalización de datos del modal
- Generación del libro Excel (.xlsx) siguiendo la primera hoja compartida
- Validación de correo registrado del usuario y destinatarios departamentales
"""

import io
import json
import re
from datetime import datetime
from decimal import Decimal, InvalidOperation
from urllib.parse import quote, urlencode

from django.core.exceptions import ValidationError
from django.core.validators import validate_email

import openpyxl
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
from openpyxl.utils import get_column_letter


def usuario_tiene_correo_valido(user):
    """
    Verifica si el usuario autenticado posee un correo electrónico
    registrado y con formato válido en el sistema.
    Retorna `(es_valido, email_limpio)`.
    """
    if not user or not getattr(user, 'is_authenticated', False):
        return False, ''

    email = (getattr(user, 'email', '') or '').strip()
    if not email:
        return False, ''

    try:
        validate_email(email)
    except ValidationError:
        return False, ''

    return True, email


def parsear_correos_destinatarios(raw_value):
    """
    Procesa una cadena o lista JSON de correos electrónicos separados por
    coma, punto y coma, espacio o salto de línea.
    Retorna `(correos_validos, correos_invalidos)` preservando orden y sin duplicados.
    """
    tokens = []
    if isinstance(raw_value, (list, tuple)):
        items = raw_value
    else:
        raw_str = str(raw_value or '').strip()
        if raw_str.startswith('['):
            try:
                parsed = json.loads(raw_str)
                items = parsed if isinstance(parsed, list) else [raw_str]
            except (TypeError, ValueError):
                items = [raw_str]
        else:
            items = [raw_str]

    for item in items:
        for part in re.split(r'[,;\s\r\n]+', str(item or '').strip()):
            cleaned = part.strip()
            if cleaned:
                tokens.append(cleaned)

    validos = []
    invalidos = []
    vistos = set()

    for correo in tokens:
        clave = correo.lower()
        if clave in vistos:
            continue
        vistos.add(clave)
        try:
            validate_email(correo)
            validos.append(correo)
        except ValidationError:
            invalidos.append(correo)

    return validos, invalidos


def _formatear_numero_limpio(decimal_val):
    """Formatea un Decimal eliminando ceros innecesarios después del punto."""
    norm = decimal_val.normalize()
    texto = format(norm, 'f')
    if '.' in texto:
        texto = texto.rstrip('0').rstrip('.')
    return texto or '0'


def _calcular_total_horas_hombre(personas_str, horas_str):
    """Calcula `personas * horas` si ambos son numéricos válidos; si no, retorna ''."""
    if not personas_str or not horas_str:
        return ''
    try:
        per = Decimal(personas_str.replace(',', '.'))
        hrs = Decimal(horas_str.replace(',', '.'))
        if per < 0 or hrs < 0:
            return ''
        return _formatear_numero_limpio(per * hrs)
    except (InvalidOperation, ValueError):
        return ''


def extraer_datos_fir001(data_source):
    """
    Extrae y normaliza los campos del formato FIR-001 desde un dict o QueryDict.
    """
    def _get(key, max_len=300):
        val = data_source.get(key, '') if hasattr(data_source, 'get') else ''
        return str(val or '').strip()[:max_len]

    horas_personas = _get('horas_personas', 30)
    horas_duracion = _get('horas_duracion', 30)
    horas_total = _calcular_total_horas_hombre(horas_personas, horas_duracion)
    if not horas_total:
        horas_total = _get('horas_total', 30)

    return {
        'id_registro': _get('id_registro', 30),
        'num_parte': _get('num_parte', 120),
        'descripcion': _get('descripcion', 200),
        'fecha': _get('fecha', 60),
        'inspector': _get('inspector', 100),
        'cantidad': _get('cantidad', 50),
        'proveedor': _get('proveedor', 150),
        'lote': _get('lote', 100),
        'defecto': _get('defecto', 500),
        'muestra_aql': _get('muestra_aql', 50),
        'rechazos': _get('rechazos', 50),
        'descripcion_retrabajo': _get('descripcion_retrabajo', 500),
        'sir': _get('sir', 60),
        'rr': _get('rr', 60),
        'dev': _get('dev', 60),
        'buenas': _get('buenas', 50),
        'retrabajadas': _get('retrabajadas', 50),
        'malas': _get('malas', 50),
        'horas_personas': horas_personas,
        'horas_duracion': horas_duracion,
        'horas_total': horas_total,
        'fecha_retrabajo': _get('fecha_retrabajo', 60),
        'responsable': _get('responsable', 120),
        'folio': _get('folio', 50),
    }


def _border(top=None, bottom=None, left=None, right=None):
    return Border(
        top=Side(style=top) if top else Side(),
        bottom=Side(style=bottom) if bottom else Side(),
        left=Side(style=left) if left else Side(),
        right=Side(style=right) if right else Side(),
    )


def _aplicar_marco_rojo(ws, c0, c5):
    """Dibuja el marco rojo perimetral (filas 2-33, columnas c0-c5) de cada tarjeta FIR-001."""
    fill_rojo = PatternFill(start_color="FFFF0000", end_color="FFFF0000", fill_type="solid")

    for col in range(c0, c5 + 1):
        cell_top = ws.cell(row=2, column=col)
        cell_top.fill = fill_rojo
        cell_top.border = _border(
            top='thick',
            bottom='thick' if c0 < col < c5 else None,
            left='thick' if col == c0 else None,
            right='thick' if col == c5 else None,
        )

        cell_bottom = ws.cell(row=33, column=col)
        cell_bottom.fill = fill_rojo
        cell_bottom.border = _border(
            bottom='thick',
            left='thick' if col == c0 else None,
            right='thick' if col == c5 else None,
        )

    for row in range(3, 33):
        left_cell = ws.cell(row=row, column=c0)
        left_cell.fill = fill_rojo
        left_cell.border = _border(left='thick', right='thick')

        right_cell = ws.cell(row=row, column=c5)
        right_cell.fill = fill_rojo
        right_cell.border = _border(right='thick')


def _renderizar_tarjeta_fir001(ws, col_offset, datos):
    """
    Renderiza una tarjeta completa FIR-001 ("RECHAZADO NO USAR")
    a partir de `col_offset` (0 para la tarjeta izquierda B..G, 8 para J..O).
    """
    c0 = 2 + col_offset
    c1 = 3 + col_offset
    c2 = 4 + col_offset
    c3 = 5 + col_offset
    c4 = 6 + col_offset
    c5 = 7 + col_offset

    _aplicar_marco_rojo(ws, c0, c5)

    font_header = Font(name="Geneva", size=18, bold=True)
    font_label = Font(name="Tahoma", size=11, bold=False)
    font_val_lg = Font(name="Tahoma", size=12, bold=True)
    font_val_md = Font(name="Tahoma", size=11, bold=True)
    font_val_sm = Font(name="Tahoma", size=9, bold=True)
    font_defecto = Font(name="Arial", size=12, bold=True)
    font_folio_lbl = Font(name="Tahoma", size=10, bold=True)
    font_folio_val = Font(name="Tahoma", size=12, bold=True)

    # Fila 3: Título principal
    ws.merge_cells(start_row=3, start_column=c1, end_row=3, end_column=c4)
    title_cell = ws.cell(row=3, column=c1, value="RECHAZADO NO USAR")
    title_cell.font = font_header
    title_cell.alignment = Alignment(horizontal="center", vertical="center")
    for col in range(c1, c4 + 1):
        ws.cell(row=3, column=col).border = _border(
            bottom='thick',
            right='thick' if col == c4 else None,
        )

    # Filas 4-5: NO. DE PARTE | DESCRIPCION
    ws.cell(row=4, column=c1, value="NO. DE PARTE").font = font_label
    ws.cell(row=4, column=c1).border = _border(top='thick')
    ws.cell(row=4, column=c2).border = _border(right='thick')
    ws.cell(row=4, column=c3, value="DESCRIPCION").font = font_label
    ws.cell(row=4, column=c4).border = _border(right='thick')

    ws.merge_cells(start_row=5, start_column=c1, end_row=5, end_column=c2)
    ws.merge_cells(start_row=5, start_column=c3, end_row=5, end_column=c4)
    parte_cell = ws.cell(row=5, column=c1, value=datos['num_parte'])
    parte_cell.font = font_val_lg
    parte_cell.alignment = Alignment(horizontal="left", vertical="center")
    desc_cell = ws.cell(row=5, column=c3, value=datos['descripcion'])
    desc_cell.font = font_val_lg
    desc_cell.alignment = Alignment(horizontal="left", vertical="center")
    ws.cell(row=5, column=c1).border = _border(bottom='thick', left='thick', right='thick')
    ws.cell(row=5, column=c2).border = _border(bottom='thick', right='thick')
    ws.cell(row=5, column=c3).border = _border(bottom='thick', right='thick')
    ws.cell(row=5, column=c4).border = _border(bottom='thick', right='thick')

    # Filas 6-7: FECHA | INSPECTOR
    ws.cell(row=6, column=c1, value="FECHA:").font = font_label
    ws.cell(row=6, column=c1).border = _border(top='thick')
    ws.cell(row=6, column=c2).border = _border(top='thick', right='thick')
    ws.cell(row=6, column=c3, value="INSPECTOR").font = font_label
    ws.cell(row=6, column=c3).border = _border(top='thick')
    ws.cell(row=6, column=c4).border = _border(right='thick')

    ws.merge_cells(start_row=7, start_column=c1, end_row=7, end_column=c2)
    ws.merge_cells(start_row=7, start_column=c3, end_row=7, end_column=c4)
    fecha_cell = ws.cell(row=7, column=c1, value=datos['fecha'])
    fecha_cell.font = font_val_lg
    fecha_cell.alignment = Alignment(horizontal="left", vertical="center")
    insp_cell = ws.cell(row=7, column=c3, value=datos['inspector'])
    insp_cell.font = font_val_md
    insp_cell.alignment = Alignment(horizontal="left", vertical="center")
    ws.cell(row=7, column=c1).border = _border(bottom='thick', right='thick')
    ws.cell(row=7, column=c2).border = _border(bottom='thick', right='thick')
    ws.cell(row=7, column=c3).border = _border(right='thick')
    ws.cell(row=7, column=c4).border = _border(right='thick')

    # Filas 8-9: CANTIDAD / LOTE | PROVEEDOR
    ws.cell(row=8, column=c1, value="CANTIDAD").font = font_label
    ws.cell(row=8, column=c1).border = _border(top='thick', bottom='thick')
    cant_cell = ws.cell(row=8, column=c2, value=datos['cantidad'])
    cant_cell.font = font_val_md
    cant_cell.alignment = Alignment(horizontal="center", vertical="center")
    cant_cell.border = _border(top='thick', bottom='thick', right='thick')

    ws.cell(row=8, column=c3, value="PROVEEDOR").font = font_label
    ws.cell(row=8, column=c3).border = _border(top='thick')
    ws.cell(row=8, column=c4).border = _border(top='thick', right='thick')

    ws.cell(row=9, column=c1, value="LOTE").font = font_label
    ws.cell(row=9, column=c1).border = _border(bottom='thick', left='thick')
    lote_cell = ws.cell(row=9, column=c2, value=datos['lote'])
    lote_cell.font = font_val_md
    lote_cell.alignment = Alignment(horizontal="center", vertical="center")
    lote_cell.border = _border(top='thick', bottom='thick', right='thick')

    ws.merge_cells(start_row=9, start_column=c3, end_row=9, end_column=c4)
    prov_cell = ws.cell(row=9, column=c3, value=datos['proveedor'])
    prov_cell.font = font_val_sm
    prov_cell.alignment = Alignment(horizontal="center", vertical="center", wrap_text=True)
    ws.cell(row=9, column=c3).border = _border(bottom='thick', left='thick', right='thick')
    ws.cell(row=9, column=c4).border = _border(bottom='thick', right='thick')

    # Filas 10-12: DEFECTO
    ws.cell(row=10, column=c1, value="DEFECTO:").font = font_label
    ws.cell(row=10, column=c1).border = _border(top='thick', left='thick')
    ws.cell(row=10, column=c2).border = _border(top='thick')
    ws.cell(row=10, column=c3).border = _border(top='thick')
    ws.cell(row=10, column=c4).border = _border(top='thick', right='thick')

    ws.merge_cells(start_row=11, start_column=c1, end_row=12, end_column=c4)
    defecto_cell = ws.cell(row=11, column=c1, value=datos['defecto'])
    defecto_cell.font = font_defecto
    defecto_cell.alignment = Alignment(horizontal="center", vertical="center", wrap_text=True)
    ws.cell(row=11, column=c1).border = _border(left='thick', right='thick')
    ws.cell(row=11, column=c4).border = _border(right='thick')
    ws.cell(row=12, column=c1).border = _border(bottom='thick', left='thick')
    ws.cell(row=12, column=c2).border = _border(bottom='thick')
    ws.cell(row=12, column=c3).border = _border(bottom='thick')
    ws.cell(row=12, column=c4).border = _border(bottom='thick', right='thick')

    # Fila 13: MUESTRA (AQL) | RECHAZOS
    muestra_lbl = ws.cell(row=13, column=c1, value="MUESTRA (AQL)")
    muestra_lbl.font = font_label
    muestra_lbl.alignment = Alignment(horizontal="left", vertical="center")

    muestra_val = ws.cell(row=13, column=c2, value=datos['muestra_aql'])
    muestra_val.font = font_val_md
    muestra_val.alignment = Alignment(horizontal="center", vertical="center")
    muestra_val.border = _border(bottom='medium')

    rech_lbl = ws.cell(row=13, column=c3, value="RECHAZOS ")
    rech_lbl.font = font_label
    rech_lbl.alignment = Alignment(horizontal="right", vertical="center")

    rech_val = ws.cell(row=13, column=c4, value=datos['rechazos'])
    rech_val.font = font_val_md
    rech_val.alignment = Alignment(horizontal="center", vertical="center")
    rech_val.border = _border(bottom='medium', right='thick')

    # Filas 14-19: DESCRIPCION DEL RETRABAJO + SIR / R&R / DEV#
    for row in range(14, 19):
        ws.cell(row=row, column=c4).border = _border(right='thick')

    ws.cell(row=15, column=c1, value="DESCRIPCION DEL RETRABAJO").font = font_label

    if datos['descripcion_retrabajo']:
        ws.merge_cells(start_row=16, start_column=c1, end_row=17, end_column=c4)
        retrabajo_cell = ws.cell(row=16, column=c1, value=datos['descripcion_retrabajo'])
        retrabajo_cell.font = font_val_md
        retrabajo_cell.alignment = Alignment(horizontal="left", vertical="top", wrap_text=True)

    sir_val = datos['sir'] or '________'
    rr_val = datos['rr'] or '_________'
    dev_val = datos['dev'] or '_________'
    if datos['sir'] or datos['rr'] or datos['dev']:
        linea_refs = f" SIR: {sir_val}       R&R: {rr_val}      DEV#: {dev_val}"
    else:
        linea_refs = " SIR________       R&R _________      DEV# _________"
    ws.cell(row=18, column=c1, value=linea_refs).font = font_label

    ws.cell(row=19, column=c1).border = _border(bottom='thick', left='thick')
    ws.cell(row=19, column=c2).border = _border(bottom='thick')
    ws.cell(row=19, column=c3).border = _border(bottom='thick')
    ws.cell(row=19, column=c4).border = _border(bottom='thick', right='thick')

    # Filas 20-31: RESULTADOS DEL RETRABAJO y cierre
    for row in range(20, 31):
        ws.cell(row=row, column=c4).border = _border(right='thick')

    ws.cell(row=20, column=c1, value="RESULTADOS DEL RETRABAJO").font = font_label
    ws.cell(
        row=22, column=c1,
        value=f"BUENAS: {datos['buenas']}" if datos['buenas'] else "BUENAS: _________________________"
    ).font = font_val_md if datos['buenas'] else font_label
    ws.cell(
        row=23, column=c1,
        value=f"RETRABAJADAS: {datos['retrabajadas']}" if datos['retrabajadas'] else "RETRABAJADAS: __________________"
    ).font = font_val_md if datos['retrabajadas'] else font_label
    ws.cell(
        row=24, column=c1,
        value=f"MALAS: {datos['malas']}" if datos['malas'] else "MALAS: __________________________"
    ).font = font_val_md if datos['malas'] else font_label

    if datos['horas_personas'] or datos['horas_duracion'] or datos['horas_total']:
        per_txt = datos['horas_personas'] or '___'
        hrs_txt = datos['horas_duracion'] or '___'
        tot_txt = datos['horas_total'] or '___'
        hh_text = f"HORAS HOMBRE: {per_txt} (per) x {hrs_txt} (hrs) = {tot_txt}"
    else:
        hh_text = "HORAS HOMBRE: ______(per)x______ (hrs)=______"
    ws.cell(row=26, column=c1, value=hh_text).font = font_label

    ws.cell(
        row=28, column=c1,
        value=f"FECHA: {datos['fecha_retrabajo']}" if datos['fecha_retrabajo'] else "FECHA: _________________________"
    ).font = font_label
    ws.cell(
        row=30, column=c1,
        value=f"FIRMA DEL RESPONSABLE: {datos['responsable']}" if datos['responsable'] else "FIRMA DEL RESPONSABLE:____________________"
    ).font = font_label

    ws.cell(row=31, column=c1).border = _border(bottom='thick')
    ws.cell(row=31, column=c2).border = _border(bottom='thick')
    ws.cell(row=31, column=c3).border = _border(bottom='thick')
    ws.cell(row=31, column=c4).border = _border(bottom='thick', right='thick')

    # Fila 32: FOLIO # y código de formato FIR-001
    folio_lbl = ws.cell(row=32, column=c1, value="FOLIO # ")
    folio_lbl.font = font_folio_lbl
    folio_lbl.alignment = Alignment(horizontal="right", vertical="center")
    folio_lbl.border = _border(top='thick', bottom='thick')

    folio_val = datos['folio']
    if folio_val and folio_val.isdigit():
        folio_val = int(folio_val)
    folio_cell = ws.cell(row=32, column=c2, value=folio_val)
    folio_cell.font = font_folio_val
    folio_cell.alignment = Alignment(horizontal="center", vertical="center")
    folio_cell.border = _border(top='thin', bottom='thin', left='thin', right='thin')

    ws.cell(row=32, column=c3).border = _border(top='thick', bottom='thick')

    cod_cell = ws.cell(row=32, column=c4, value="FIR-001")
    cod_cell.font = font_val_md
    cod_cell.alignment = Alignment(horizontal="right", vertical="center")
    cod_cell.border = _border(top='thick', bottom='thick', right='thick')


def generar_workbook_fir001(datos):
    """
    Genera el libro Excel (.xlsx) del formato FIR-001 ("RECHAZADO NO USAR")
    con dos copias lado a lado en orientación horizontal, replicando la
    primera hoja de la plantilla corporativa.
    """
    wb = openpyxl.Workbook()
    ws = wb.active
    ws.title = "FIR-001"
    ws.views.sheetView[0].showGridLines = True
    ws.page_setup.orientation = ws.ORIENTATION_LANDSCAPE

    anchos_columna = {
        'A': 1.0,
        'B': 5.71, 'C': 12.29, 'D': 12.71, 'E': 16.86, 'F': 11.57, 'G': 5.71,
        'H': 2.0, 'I': 1.86,
        'J': 5.71, 'K': 12.29, 'L': 12.71, 'M': 16.43, 'N': 11.57, 'O': 5.71,
    }
    for col_letter, width in anchos_columna.items():
        ws.column_dimensions[col_letter].width = width

    altos_fila = {
        1: 7.5, 2: 30.0, 3: 35.25,
        4: 15.75, 5: 15.75, 6: 15.75, 7: 15.75, 8: 15.75, 9: 16.7, 10: 15.75,
        11: 42.2, 12: 39.0, 13: 15.75,
        14: 14.25, 15: 14.25, 16: 14.25, 17: 14.25, 18: 14.25,
        19: 15.0, 20: 15.0, 21: 10.5,
        22: 14.25, 23: 14.25, 24: 18.0,
        25: 14.25, 26: 14.25, 27: 14.25, 28: 14.25, 29: 14.25, 30: 14.25,
        31: 15.0, 32: 18.75, 33: 27.4,
    }
    for row_idx, height in altos_fila.items():
        ws.row_dimensions[row_idx].height = height

    # Renderizar las dos tarjetas idénticas lado a lado (B..G y J..O)
    for col_offset in (0, 8):
        _renderizar_tarjeta_fir001(ws, col_offset, datos)

    return wb


def workbook_to_bytes(wb):
    """Serializa un Workbook de openpyxl en bytes listos para descarga o adjunto."""
    buffer = io.BytesIO()
    wb.save(buffer)
    return buffer.getvalue()


def nombre_archivo_fir001(datos):
    """Construye un nombre de archivo seguro para el Excel FIR-001."""
    lote_slug = re.sub(r'[^A-Za-z0-9_-]+', '_', datos.get('lote') or 'SinLote').strip('_') or 'SinLote'
    folio_slug = re.sub(r'[^A-Za-z0-9_-]+', '_', datos.get('folio') or '').strip('_')
    marca = datetime.now().strftime('%Y%m%d_%H%M')
    if folio_slug:
        return f"FIR-001_Folio-{folio_slug}_Lote-{lote_slug}_{marca}.xlsx"
    return f"FIR-001_Lote-{lote_slug}_{marca}.xlsx"


def construir_cuerpo_correo_fir001(datos, usuario_nombre, usuario_email, mensaje_adicional=''):
    """Genera el cuerpo legible del correo de notificación para departamentos."""
    hh_resumen = "N/A"
    if datos['horas_personas'] or datos['horas_duracion'] or datos['horas_total']:
        hh_resumen = f"{datos['horas_personas'] or '?'} per x {datos['horas_duracion'] or '?'} hrs = {datos['horas_total'] or '?'} hrs-hombre"

    lineas = [
        "NOTIFICACIÓN DE MATERIAL RECHAZADO - FORMATO FIR-001 (RECHAZADO NO USAR)",
        "=" * 72,
        f"Enviado por: {usuario_nombre} ({usuario_email})",
        f"Fecha de envío: {datetime.now().strftime('%d/%m/%Y %H:%M')}",
        "",
        "1. IDENTIFICACIÓN DEL MATERIAL",
        f"   - Folio #: {datos['folio'] or 'N/A'}",
        f"   - No. de Parte: {datos['num_parte'] or 'N/A'}",
        f"   - Descripción: {datos['descripcion'] or 'N/A'}",
        f"   - Lote: {datos['lote'] or 'N/A'}",
        f"   - Proveedor: {datos['proveedor'] or 'N/A'}",
        f"   - Cantidad: {datos['cantidad'] or 'N/A'}",
        f"   - Fecha Inspección: {datos['fecha'] or 'N/A'}",
        f"   - Inspector: {datos['inspector'] or 'N/A'}",
        "",
        "2. DEFECTO Y MUESTREO",
        f"   - Defecto: {datos['defecto'] or 'N/A'}",
        f"   - Muestra (AQL): {datos['muestra_aql'] or 'N/A'}",
        f"   - Rechazos: {datos['rechazos'] or 'N/A'}",
        "",
        "3. RETRABAJO Y RESULTADOS",
        f"   - Descripción del Retrabajo: {datos['descripcion_retrabajo'] or 'N/A'}",
        f"   - Referencias: SIR={datos['sir'] or '---'} | R&R={datos['rr'] or '---'} | DEV#={datos['dev'] or '---'}",
        f"   - Resultados: Buenas={datos['buenas'] or '0'} | Retrabajadas={datos['retrabajadas'] or '0'} | Malas={datos['malas'] or '0'}",
        f"   - Horas Hombre: {hh_resumen}",
        f"   - Fecha Cierre/Retrabajo: {datos['fecha_retrabajo'] or 'N/A'}",
        f"   - Responsable: {datos['responsable'] or 'N/A'}",
    ]

    if mensaje_adicional:
        lineas.extend([
            "",
            "4. NOTAS ADICIONALES PARA DEPARTAMENTOS",
            f"   {mensaje_adicional}",
        ])

    lineas.extend([
        "",
        "Se adjunta el formato FIR-001 en archivo Excel (.xlsx).",
    ])
    return "\n".join(lineas)


def construir_urls_redaccion_correo(destinatarios, asunto, cuerpo):
    """
    Construye las URLs nativas para abrir la ventana de redacción de correo
    en Gmail Web, Outlook Web (Microsoft 365) y cliente predeterminado (mailto:).
    """
    to_str = ",".join(destinatarios or [])
    gmail_url = "https://mail.google.com/mail/?" + urlencode({
        'view': 'cm',
        'fs': '1',
        'to': to_str,
        'su': asunto,
        'body': cuerpo,
    })
    outlook_url = "https://outlook.office.com/mail/deeplink/compose?" + urlencode({
        'to': to_str,
        'subject': asunto,
        'body': cuerpo,
    })
    mailto_query = urlencode({'subject': asunto, 'body': cuerpo}, quote_via=quote)
    mailto_url = f"mailto:{quote(to_str, safe=',@')}?{mailto_query}"

    return {
        'gmail': gmail_url,
        'outlook': outlook_url,
        'mailto': mailto_url,
    }
