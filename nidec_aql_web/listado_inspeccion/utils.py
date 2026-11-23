# modulo_principal/utils.py

def obtener_muestra_aql(cantidad_lote, nivel_aql):
    """
    Basado en la tabla de Muestreo C=0 (image_8aeb2e.png).
    Retorna la cantidad de muestra requerida. 
    Si el lote cae en zona sombreada o la muestra supera el lote, retorna el 100% del lote.
    """
    # Asegurar que el nivel_aql sea un float limpio para evitar errores de precisión al buscar en el diccionario
    try:
        nivel_aql = round(float(nivel_aql), 3)
    except (ValueError, TypeError):
        return 0

    # Límites superiores de cada rango de lote según la tabla (2 to 8, 9 to 15, etc.)
    limites_lote = [
        8, 15, 25, 50, 90, 150, 280, 500, 1200, 
        3200, 10000, 35000, 150000, 500000, float('inf') 
    ]
    
    # Mapeo de niveles AQL a sus respectivas muestras por rango.
    # El valor -1 representa las zonas sombreadas en la tabla (Inspección 100%).
    tabla_aql = {
        0.010: [-1, -1, -1, -1, -1, -1, -1, -1, -1, 1250, 1250, 1250, 1250, 1250, 1750],
        0.015: [-1, -1, -1, -1, -1, -1, -1, -1, 800, 800, 800, 800, 800, 800, 1200],
        0.025: [-1, -1, -1, -1, -1, -1, -1, -1, 500, 500, 500, 500, 500, 750, 1112],
        0.040: [-1, -1, -1, -1, -1, -1, -1, 315, 315, 315, 315, 315, 490, 715, 715],
        0.065: [-1, -1, -1, -1, -1, -1, 200, 200, 200, 200, 200, 300, 476, 476, 556],
        0.100: [-1, -1, -1, -1, -1, 125, 125, 125, 125, 125, 192, 294, 294, 345, 435],
        0.150: [-1, -1, -1, -1, 80, 80, 80, 80, 80, 120, 189, 189, 218, 270, 303],
        0.250: [-1, -1, -1, -1, 50, 50, 50, 50, 75, 116, 116, 135, 170, 200, 244],
        0.400: [-1, -1, -1, 32, 32, 32, 32, 48, 73, 73, 86, 108, 123, 156, 189],
        0.650: [-1, -1, 20, 20, 20, 20, 20, 47, 47, 53, 68, 77, 96, 119, 143],
        1.000: [-1, 13, 13, 13, 13, 13, 20, 29, 34, 42, 50, 60, 74, 90, 102],
        1.500: [-1, 8, 8, 8, 8, 12, 19, 21, 27, 35, 38, 46, 56, 64, 64],
        2.500: [5, 5, 5, 5, 7, 11, 13, 16, 19, 23, 29, 35, 40, 40, 40],
        4.000: [3, 3, 3, 5, 6, 7, 10, 11, 15, 18, 22, 29, 29, 29, 29],
        6.500: [2, 2, 3, 5, 5, 6, 7, 9, 11, 13, 15, 15, 15, 15, 15],
        10.000: [2, 2, 2, 3, 4, 5, 6, 7, 8, 9, 9, 9, 9, 9, 9]
    }
    
    # Validaciones de seguridad
    if nivel_aql not in tabla_aql or cantidad_lote < 2:
        return 0 
        
    lista_muestras = tabla_aql[nivel_aql]
    
    # Iterar sobre los límites para encontrar el rango del lote
    for indice, limite in enumerate(limites_lote):
        if cantidad_lote <= limite:
            muestra = lista_muestras[indice]
            
            # Regla de inspección 100%: Si cae en zona sombreada (-1) o la muestra calculada supera el lote físico
            if muestra == -1 or muestra >= cantidad_lote:
                return cantidad_lote
                
            return muestra
            
    return 0

import os
import re
import glob
import time

# Caché en memoria (incluye aciertos y fallos recientes para no repetir búsquedas en red)
_CACHE_DIBUJOS = {}
_TTL_NO_ENCONTRADO = 60  # Segundos que recuerda que un NP no existe para no re-buscar

def buscar_archivo_dibujo(num_parte, ruta_directorio):
    """
    Busca un archivo PDF que coincida o sea similar (estilo LIKE) al número de parte dado.
    Optimizado tanto para aciertos como para fallos inmediatos (sin barridos lentos de red).
    """
    if not ruta_directorio or not num_parte:
        return None

    np_limpio = num_parte.strip().upper()
    if len(np_limpio) < 3:
        return None

    ahora = time.time()
    cache_key = (np_limpio, ruta_directorio)

    # 1. Revisar caché (aciertos y fallos recientes)
    if cache_key in _CACHE_DIBUJOS:
        rel_cached, ts = _CACHE_DIBUJOS[cache_key]
        if rel_cached is None:
            # Si ya sabemos que no existe hace menos de 60s, abortar al instante (0 ms)
            if ahora - ts < _TTL_NO_ENCONTRADO:
                return None
        elif os.path.isfile(os.path.join(ruta_directorio, rel_cached)):
            return rel_cached

    # 2. Generar únicamente los candidatos esenciales (máximo 3)
    candidatos = [np_limpio]

    # Quitar sufijos tipo "0005" o ceros finales (ej. X273321280005 -> X27332128)
    cand_sin_sufijo = re.sub(r'0+\d{0,4}$', '', np_limpio)
    if cand_sin_sufijo and len(cand_sin_sufijo) >= 5 and cand_sin_sufijo not in candidatos:
        candidatos.append(cand_sin_sufijo)

    # Si no tenía ceros intermedios pero es un NP largo (> 9 chars), probar sin los últimos 4 dígitos
    if len(np_limpio) > 9:
        cand_recorte = np_limpio[:-4]
        if len(cand_recorte) >= 5 and cand_recorte not in candidatos:
            candidatos.append(cand_recorte)

    # =========================================================================
    # FASE 1: BÚSQUEDA DIRECTA O(1) (2 a 3 peticiones puntuales, ~1-2 ms)
    # Windows/SMB es insensible a mayúsculas, no hace falta duplicar .pdf y .PDF
    # =========================================================================
    for cand in candidatos:
        archivo_directo = os.path.join(ruta_directorio, f"{cand}.pdf")
        if os.path.isfile(archivo_directo):
            rel_res = os.path.basename(archivo_directo)
            _CACHE_DIBUJOS[cache_key] = (rel_res, ahora)
            return rel_res

    # =========================================================================
    # FASE 2: UNA SOLA CONSULTA INDEXADA POR PREFIJO (B-Tree NTFS)
    # Usamos el candidato base más corto (ej. "X27332128*.pdf") que abarca todas
    # las variantes que inicien con esa raíz en una única operación de red.
    # Si no hay resultado, retorna None de inmediato sin escanear toda la carpeta.
    # =========================================================================
    prefijo_base = candidatos[-1]  # El candidato con el sufijo ya recortado
    patron = os.path.join(ruta_directorio, f"{prefijo_base}*.pdf")
    primer_match = next(glob.iglob(patron), None)

    if primer_match:
        rel_res = os.path.relpath(primer_match, ruta_directorio)
        _CACHE_DIBUJOS[cache_key] = (rel_res, ahora)
        return rel_res

    # Registrar fallo en caché y retornar de inmediato sin perder tiempo
    _CACHE_DIBUJOS[cache_key] = (None, ahora)
    return None


# =========================================================================
# CÁLCULO DE PARTES POR MILLÓN (PPM) Y PORCENTAJE DE RECHAZO AQL C=0
# =========================================================================

def calcular_ppm_y_porcentaje(defectos, tamano_muestra, decimales=2):
    """
    Calcula las Partes Por Millón (PPM) y el porcentaje de defectos encontrados
    en una muestra AQL inspeccionada, proyectados a un volumen de un millón de unidades.

    Paso 1: Se toma la cantidad de piezas defectuosas detectadas durante la inspección.
    Paso 2: Se divide esta cantidad entre el tamaño de la muestra requerida por el AQL
            (no entre la cantidad total del lote). Proporción = defectos / tamano_muestra.
    Paso 3: Este valor se multiplica por 1,000,000 (PPM).
    Paso 4: En paralelo, se calcula el porcentaje multiplicando la proporción por 100.
    
    Parámetros:
        defectos (int|float): Cantidad de piezas defectuosas detectadas.
        tamano_muestra (int|float): Tamaño de la muestra según tabla militar AQL C=0.
        decimales (int): Cantidad de decimales a redondear (por defecto 2).

    Retorna:
        tuple (float, float): (ppm, porcentaje) redondeados.
    """
    try:
        cant_defectos = float(defectos or 0)
        muestra = float(tamano_muestra or 0)
    except (ValueError, TypeError):
        return 0.0, 0.0

    if muestra <= 0 or cant_defectos <= 0:
        return 0.0, 0.0

    defectos_acotados = min(cant_defectos, muestra)
    proporcion = min(1.0, defectos_acotados / muestra)
    ppm = proporcion * 1_000_000.0
    porcentaje = proporcion * 100.0

    return round(ppm, decimales), round(porcentaje, decimales)


def calcular_metricas_rechazo(malos_medibles, muestra_medible, malos_visuales, muestra_visual, decimales=2):
    """
    Calcula las métricas completas de Partes Por Millón (PPM) y porcentajes de
    rechazo para el dictamen final de inspección:
      - PPMs medibles y su porcentaje
      - PPMs visuales y su porcentaje
      - PPMs totales y su porcentaje acumulado
      - Muestras y cantidades de defectos
    
    PPMs Totales se proyecta sumando las tasas de defectos encontradas en las muestras:
    ppm_total = ppm_medible + ppm_visual (o cálculo proporcional según corresponda).
    """
    ppm_med, pct_med = calcular_ppm_y_porcentaje(malos_medibles, muestra_medible, decimales)
    ppm_vis, pct_vis = calcular_ppm_y_porcentaje(malos_visuales, muestra_visual, decimales)

    def_med_acotado = min(max(0.0, float(malos_medibles or 0)), max(0.0, float(muestra_medible or 0))) if float(muestra_medible or 0) > 0 else 0.0
    def_vis_acotado = min(max(0.0, float(malos_visuales or 0)), max(0.0, float(muestra_visual or 0))) if float(muestra_visual or 0) > 0 else 0.0
    muestra_combinada = max(0.0, float(muestra_medible or 0)) + max(0.0, float(muestra_visual or 0))
    prop_tot = min(1.0, (def_med_acotado + def_vis_acotado) / muestra_combinada) if ((def_med_acotado + def_vis_acotado) > 0 and muestra_combinada > 0) else 0.0
    ppm_tot = round(prop_tot * 1_000_000.0, decimales)
    pct_tot = round(prop_tot * 100.0, decimales)

    try:
        med_def = int(malos_medibles or 0)
    except (ValueError, TypeError):
        med_def = 0

    try:
        vis_def = int(malos_visuales or 0)
    except (ValueError, TypeError):
        vis_def = 0

    try:
        med_mue = int(muestra_medible or 0)
    except (ValueError, TypeError):
        med_mue = 0

    try:
        vis_mue = int(muestra_visual or 0)
    except (ValueError, TypeError):
        vis_mue = 0

    return {
        'ppm_medible': ppm_med,
        'pct_medible': pct_med,
        'porcentaje_medible': pct_med,
        'ppm_visual': ppm_vis,
        'pct_visual': pct_vis,
        'porcentaje_visual': pct_vis,
        'ppm_total': ppm_tot,
        'pct_total': pct_tot,
        'porcentaje_total': pct_tot,
        'malos_medibles': med_def,
        'malos_visuales': vis_def,
        'total_defectos': med_def + vis_def,
        'muestra_medible': med_mue,
        'muestra_visual': vis_mue,
    }


def obtener_planta_usuario(user):
    """
    Retorna el código numérico de la planta asignada al usuario autenticado
    (10 = Reynosa, 20 = Embraco Monterrey). Si el usuario no tiene perfil
    configurado o tiene un valor distinto, retorna 10 por defecto.
    """
    if user and getattr(user, 'is_authenticated', False):
        try:
            perfil = user.perfil
        except Exception:
            perfil = None
        if perfil and getattr(perfil, 'planta', None) in (10, 20):
            return perfil.planta
    return 10
