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