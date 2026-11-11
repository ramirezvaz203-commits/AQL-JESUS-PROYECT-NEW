"""
=============================================================================
VISTAS: ADMINISTRACIÓN DE NÚMEROS DE PARTE - NIDEC AQL
Módulo de captura unificada de componentes, AQL, reglas de Skip Lot y características.
Adaptado a la arquitectura normalizada:
- tblrec_catalogonp: Catálogo maestro de Números de Parte y ECO
- tblrec_partprov: Asociación Parte-Proveedor, AQL y reglas de Skip Lot
- tblrec_caracteristicas: Dimensiones, tolerancias y métodos de inspección
- tbl_herramientas: Catálogo de instrumentos de medición
=============================================================================
"""

import json
from django.db import transaction
from django.http import JsonResponse, HttpResponseNotAllowed
from django.shortcuts import render
from django.views.decorators.csrf import ensure_csrf_cookie
from django.views.decorators.cache import never_cache
from django.contrib.auth.decorators import login_required
from main.decorators import permiso_modulo_requerido

from adm_numeros.models import (
    tblrec_catalogonp,
    tblrec_partprov,
    tblrec_caracteristicas,
    herramientas,
)


@login_required(login_url='main:login')
@permiso_modulo_requerido('acceso_principal')
@ensure_csrf_cookie
def agregar_num_parte_view(request):
    """
    Renderiza la interfaz gráfica principal de administración de Números de Parte.
    Layout de pantalla dividida con panel de búsqueda lateral y formulario en tarjetas.
    Incluye la lista maestra de herramientas de medición para el método de inspección.
    """
    lista_herramientas = list(
        herramientas.objects
        .exclude(descripcion__isnull=True)
        .exclude(descripcion='')
        .values_list('descripcion', flat=True)
        .order_by('descripcion')
    )
    herramientas_limpias = sorted(list({h.strip().upper() for h in lista_herramientas if h and h.strip()}))

    return render(request, 'adm_numeros/adm_numparte.html', {
        'herramientas': herramientas_limpias
    })


def api_get_herramientas(request):
    """
    Devuelve la lista única y ordenada de herramientas de medición registradas en tbl_herramientas.
    Utilizada para alimentar la lista desplegable en el método de inspección.
    """
    try:
        lista = list(
            herramientas.objects
            .exclude(descripcion__isnull=True)
            .exclude(descripcion='')
            .values_list('descripcion', flat=True)
            .order_by('descripcion')
        )
        herramientas_limpias = sorted(list({h.strip().upper() for h in lista if h and h.strip()}))
        return JsonResponse({'success': True, 'herramientas': herramientas_limpias})
    except Exception as e:
        return JsonResponse({'success': False, 'error': str(e)}, status=500)


@never_cache
def api_get_nps(request):
    """
    Devuelve la lista única y ordenada de Números de Parte registrados en el catálogo normalizado.
    Utilizado para el autocompletado del buscador en el panel izquierdo.
    """
    try:
        nps = list(
            tblrec_catalogonp.objects
            .exclude(num_parte__isnull=True)
            .exclude(num_parte='')
            .values_list('num_parte', flat=True)
            .order_by('num_parte')
        )
        return JsonResponse({'success': True, 'nps': nps})
    except Exception as e:
        return JsonResponse({'success': False, 'error': str(e)}, status=500)


@never_cache
def api_get_proveedores(request):
    """
    Devuelve la lista de proveedores asociados a un Número de Parte específico
    consultando la tabla normalizada tblrec_partprov.
    """
    np = request.GET.get('np', '').strip()
    if not np:
        return JsonResponse({'success': True, 'proveedores': []})

    try:
        proveedores = list(
            tblrec_partprov.objects
            .filter(num_parte=np)
            .exclude(proveedor__isnull=True)
            .exclude(proveedor='')
            .values_list('proveedor', flat=True)
            .distinct()
            .order_by('proveedor')
        )
        return JsonResponse({'success': True, 'proveedores': proveedores})
    except Exception as e:
        return JsonResponse({'success': False, 'error': str(e)}, status=500)


@never_cache
def api_get_detalles_np(request):
    """
    Vista GET que devuelve un JsonResponse unificado con los datos actuales del N.P.
    Integrando:
    1. Catálogo (tblrec_catalogonp): Descripción y ECO.
    2. Proveedor (tblrec_partprov): AQL Medible/Visual y Reglas de Skip Lot.
    3. Características (tblrec_caracteristicas): Matriz de tolerancias y métodos.
    """
    np = request.GET.get('np', '').strip()
    prov = request.GET.get('prov', '').strip()

    if not np:
        return JsonResponse({
            'success': False, 
            'error': 'El parámetro de Número de Parte (np) es requerido.'
        }, status=400)

    try:
        # 1. Buscar en Catálogo maestro
        catalogo = tblrec_catalogonp.objects.filter(num_parte=np).first()

        # Si no existe en catálogo, responder estructura vacía para nuevo registro
        if not catalogo:
            return JsonResponse({
                'success': True,
                'encontrado': False,
                'num_parte': np,
                'proveedor': prov,
                'descripcion': '',
                'eco': '',
                'aql_medible': '',
                'aql_visual': '',
                'skip_lot_habilitado': False,
                'alerta_calidad': False,
                'frecuencia_auditoria': 0.2000,
                'frecuencia_auditoria_limite': 0.2000,
                'meta_lotes_aprobados': 10,
                'meta_piezas_acumuladas': 100,
                'estado_skiplot': 'CALIFICANDO',
                'lotes_consecutivos_aprobados': 0,
                'muestras_acumuladas_visual': 0,
                'umbral_calificacion': 100,
                'meta_lotes': '',
                'lotes_saltar': '',
                'caracteristicas': []
            })

        descripcion = catalogo.descripcion or ''
        eco = catalogo.num_eco if catalogo.num_eco is not None else ''

        # 2. Buscar datos de Proveedor, AQL y Skip Lot
        partprov = None
        if prov:
            partprov = tblrec_partprov.objects.filter(num_parte=catalogo, proveedor=prov).first()
            if not partprov:
                partprov = tblrec_partprov.objects.filter(num_parte=catalogo, proveedor__iexact=prov).first()

        # Si no se encontró con el proveedor específico o no se especificó proveedor,
        # tomar el primer proveedor asignado a este N.P. si existe
        if not partprov:
            partprov = tblrec_partprov.objects.filter(num_parte=catalogo).first()

        proveedor_actual = partprov.proveedor if partprov else prov
        aql_medible = partprov.aql_actual_medible if (partprov and partprov.aql_actual_medible is not None) else ''
        aql_visual = partprov.aql_actual_visual if (partprov and partprov.aql_actual_visual is not None) else ''

        # Sincronización Skip-Lot ISO 2859-3 dinámica y retrocompatible
        skip_lot_habilitado = bool(partprov.skip_lot_habilitado if (partprov and partprov.skip_lot_habilitado is not None) else (partprov.skiplot_habilitado if partprov else False))
        alerta_calidad_val = bool(
            (partprov and bool(getattr(partprov, 'alerta_calidad', False))) or
            (catalogo and bool(getattr(catalogo, 'alerta_calidad', False)))
        )
        frecuencia_auditoria_val = float(partprov.frecuencia_auditoria_limite if (partprov and partprov.frecuencia_auditoria_limite is not None) else (partprov.frecuencia_auditoria if (partprov and partprov.frecuencia_auditoria is not None) else 0.2000))
        meta_lotes_aprobados_val = partprov.meta_lotes_aprobados if (partprov and partprov.meta_lotes_aprobados is not None) else (partprov.meta_lotes if (partprov and partprov.meta_lotes is not None) else 10)
        meta_piezas_acumuladas_val = partprov.meta_piezas_acumuladas if (partprov and partprov.meta_piezas_acumuladas is not None) else 100
        estado_skiplot_val = partprov.estado_skiplot if (partprov and partprov.estado_skiplot) else 'CALIFICANDO'
        lotes_consecutivos_val = partprov.lotes_consecutivos_aprobados if (partprov and partprov.lotes_consecutivos_aprobados is not None) else 0
        muestras_acumuladas_val = partprov.muestras_acumuladas_visual if (partprov and partprov.muestras_acumuladas_visual is not None) else 0

        # Columnas preexistentes legacy
        meta_lotes = partprov.meta_lotes if (partprov and partprov.meta_lotes is not None) else meta_lotes_aprobados_val
        lotes_saltar = partprov.lotes_saltar if (partprov and partprov.lotes_saltar is not None) else ''

        # 3. Consultar características normalizadas asociadas al Número de Parte
        caracteristicas_qs = tblrec_caracteristicas.objects.filter(num_parte=catalogo).order_by('id_caracteristica')
        caracteristicas_lista = []

        for r in caracteristicas_qs:
            caract_nombre = (r.caracteristica or '').strip()
            if caract_nombre:
                caracteristicas_lista.append({
                    'id': r.id_caracteristica,
                    'caracteristica': caract_nombre,
                    'mas': r.mas if r.mas is not None else '',
                    'menos': r.menos if r.menos is not None else '',
                    'met_inspeccion': r.met_inspeccion or '',
                    'categoria': (r.categoria or 'MEDIBLE').strip().upper()
                })

        return JsonResponse({
            'success': True,
            'encontrado': True,
            'num_parte': catalogo.num_parte,
            'proveedor': proveedor_actual,
            'descripcion': descripcion,
            'eco': eco,
            'aql_medible': aql_medible,
            'aql_visual': aql_visual,
            # Campos dinámicos ISO 2859-3
            'skip_lot_habilitado': skip_lot_habilitado,
            'alerta_calidad': alerta_calidad_val,
            'frecuencia_auditoria': frecuencia_auditoria_val,
            'frecuencia_auditoria_limite': frecuencia_auditoria_val,
            'meta_lotes_aprobados': meta_lotes_aprobados_val,
            'meta_piezas_acumuladas': meta_piezas_acumuladas_val,
            'estado_skiplot': estado_skiplot_val,
            'lotes_consecutivos_aprobados': lotes_consecutivos_val,
            'muestras_acumuladas_visual': muestras_acumuladas_val,
            'umbral_calificacion': meta_piezas_acumuladas_val,
            # Campos legacy preexistentes
            'meta_lotes': meta_lotes,
            'lotes_saltar': lotes_saltar,
            'caracteristicas': caracteristicas_lista,
            # Compatibilidad con frontend
            'caracteristicas_prov': caracteristicas_lista,
            'caracteristicas_gen': caracteristicas_lista
        })

    except Exception as e:
        return JsonResponse({'success': False, 'error': str(e)}, status=500)


def api_guardar_np(request):
    """
    Vista POST/PUT que recibe el JSON unificado del frontend y guarda los datos
    distribuyéndolos atómicamente en las tres tablas normalizadas:
    1. tblrec_catalogonp (Num_Parte, Descripcion, Num_ECO)
    2. tblrec_partprov (Num_parte, Proveedor, AQLs, Skip Lot)
    3. tblrec_caracteristicas (Numero_Parte, Caracteristica, Tolerancias, Método, Categoría)
    """
    if request.method not in ('POST', 'PUT'):
        return HttpResponseNotAllowed(['POST', 'PUT'])

    try:
        data = json.loads(request.body.decode('utf-8'))
    except (ValueError, UnicodeDecodeError):
        return JsonResponse({'success': False, 'error': 'Cuerpo JSON inválido o malformado.'}, status=400)

    num_parte = str(data.get('num_parte', '')).strip()
    proveedor = str(data.get('proveedor', '')).strip()
    descripcion = str(data.get('descripcion', '')).strip()
    eco = data.get('eco')
    aql_medible = data.get('aql_medible')
    aql_visual = data.get('aql_visual')
    skip_lot_habilitado = bool(data.get('skip_lot_habilitado', False))
    alerta_calidad = bool(data.get('alerta_calidad', False))
    caracteristicas_lista = data.get('caracteristicas', [])

    if not num_parte:
        return JsonResponse({'success': False, 'error': 'El Número de Parte es obligatorio.'}, status=400)

    if not proveedor:
        return JsonResponse({'success': False, 'error': 'El Proveedor es obligatorio.'}, status=400)

    # Conversión y saneamiento seguro de tipos numéricos
    try:
        num_eco_val = int(eco) if eco is not None and str(eco).strip() != '' and str(eco).strip().isdigit() else None
    except (ValueError, TypeError):
        num_eco_val = None

    try:
        aql_medible_val = float(aql_medible) if aql_medible not in (None, '') else None
    except (ValueError, TypeError):
        aql_medible_val = None

    try:
        aql_visual_val = float(aql_visual) if aql_visual not in (None, '') else None
    except (ValueError, TypeError):
        aql_visual_val = None

    estado_skiplot_val = 'SKIP_LOT' if skip_lot_habilitado else 'CALIFICANDO'
    lotes_saltar_val = 9 if skip_lot_habilitado else 0

    try:
        with transaction.atomic():
            # -------------------------------------------------------------
            # PASO 1: Catálogo Maestro (tblrec_catalogonp)
            # -------------------------------------------------------------
            catalogo, _ = tblrec_catalogonp.objects.get_or_create(num_parte=num_parte)
            catalogo.descripcion = descripcion
            catalogo.num_eco = num_eco_val
            catalogo.alerta_calidad = alerta_calidad
            catalogo.save()

            # -------------------------------------------------------------
            # PASO 2: Relación Parte-Proveedor y AQL (tblrec_partprov)
            # -------------------------------------------------------------
            partprov = tblrec_partprov.objects.filter(num_parte=catalogo, proveedor=proveedor).first()
            if not partprov:
                partprov = tblrec_partprov.objects.filter(num_parte=catalogo, proveedor__iexact=proveedor).first()

            if partprov:
                partprov.proveedor = proveedor  # Normalizar casing
                partprov.aql_actual_medible = aql_medible_val
                partprov.aql_actual_visual = aql_visual_val
                if partprov.aql_orig_medible is None:
                    partprov.aql_orig_medible = aql_medible_val
                if partprov.aql_orig_visual is None:
                    partprov.aql_orig_visual = aql_visual_val

                # Sincronización Skip-Lot
                partprov.skiplot_habilitado = skip_lot_habilitado
                partprov.skip_lot_habilitado = skip_lot_habilitado
                partprov.lotes_saltar = lotes_saltar_val
                partprov.estado_skiplot = estado_skiplot_val
                partprov.alerta_calidad = alerta_calidad

                partprov.save()
            else:
                tblrec_partprov.objects.create(
                    num_parte=catalogo,
                    proveedor=proveedor,
                    aql_orig_medible=aql_medible_val,
                    aql_orig_visual=aql_visual_val,
                    aql_actual_medible=aql_medible_val,
                    aql_actual_visual=aql_visual_val,
                    skiplot_habilitado=skip_lot_habilitado,
                    skip_lot_habilitado=skip_lot_habilitado,
                    lotes_saltar=lotes_saltar_val,
                    estado_skiplot=estado_skiplot_val,
                    lotes_consecutivos_aprobados=0,
                    muestras_acumuladas_visual=0,
                    alerta_calidad=alerta_calidad,
                )

            # -------------------------------------------------------------
            # PASO 3: Características de Inspección (tblrec_caracteristicas)
            # -------------------------------------------------------------
            # En la estructura normalizada, las características pertenecen al diseño del Número de Parte.
            # Reemplazamos las características vigentes para este Número de Parte.
            caracteristicas_validas = [
                c for c in caracteristicas_lista 
                if isinstance(c, dict) and str(c.get('caracteristica', '')).strip()
            ]

            tblrec_caracteristicas.objects.filter(num_parte=catalogo).delete()

            if caracteristicas_validas:
                nuevos_registros = []
                for item in caracteristicas_validas:
                    caract_texto = str(item.get('caracteristica', '')).strip()
                    met_inspeccion = str(item.get('met_inspeccion', '')).strip().upper()
                    categoria = str(item.get('categoria', 'MEDIBLE')).strip().upper() or 'MEDIBLE'

                    # Registrar herramienta en el catálogo de instrumentos si es nueva
                    if met_inspeccion and not herramientas.objects.filter(descripcion__iexact=met_inspeccion).exists():
                        try:
                            herramientas.objects.create(descripcion=met_inspeccion)
                        except Exception:
                            pass

                    # Conversión segura de tolerancia
                    mas_raw = item.get('mas')
                    menos_raw = item.get('menos')

                    try:
                        mas_val = float(mas_raw) if mas_raw not in (None, '', 'N/A') else None
                    except (ValueError, TypeError):
                        mas_val = None

                    try:
                        menos_val = float(menos_raw) if menos_raw not in (None, '', 'N/A') else None
                    except (ValueError, TypeError):
                        menos_val = None

                    nuevos_registros.append(
                        tblrec_caracteristicas(
                            num_parte=catalogo,
                            caracteristica=caract_texto,
                            mas=mas_val,
                            menos=menos_val,
                            met_inspeccion=met_inspeccion,
                            categoria=categoria
                        )
                    )

                tblrec_caracteristicas.objects.bulk_create(nuevos_registros)

        return JsonResponse({
            'success': True,
            'message': f'Configuración de {num_parte} ({proveedor}) guardada exitosamente en las tablas normalizadas.'
        })

    except Exception as e:
        return JsonResponse({'success': False, 'error': f'Error al guardar en base de datos: {str(e)}'}, status=500)


def api_agregar_caracteristica(request):
    """
    Vista POST para agregar una característica individual (Nominal, Max-Min o Visual)
    y persistirla directamente en tblrec_caracteristicas en la base de datos.

    Lógica de cálculo:
    - NOMINAL: Guarda el valor exacto en 'caracteristica' y tolerancias en 'mas' y 'menos'.
    - MAX_MIN: Recibe min_val (inferior) y max_val (superior).
               Calcula medida = (max_val + min_val) / 2.
               Calcula tolerancias mas/menos = (max_val - min_val) / 2.
               Guarda la medida en 'caracteristica' y las tolerancias en 'mas' y 'menos'.
    - VISUAL:  Guarda la descripción en 'caracteristica', mas=0, menos=0, categoria='VISUAL'.
    """
    if request.method != 'POST':
        return HttpResponseNotAllowed(['POST'])

    try:
        data = json.loads(request.body.decode('utf-8'))
    except (ValueError, UnicodeDecodeError):
        return JsonResponse({'success': False, 'error': 'Cuerpo JSON inválido o malformado.'}, status=400)

    num_parte = str(data.get('num_parte', '')).strip()
    tipo = str(data.get('tipo', 'NOMINAL')).strip().upper()

    if not num_parte:
        return JsonResponse({
            'success': False, 
            'error': 'El Número de Parte es obligatorio para registrar la característica.'
        }, status=400)

    met_inspeccion = str(data.get('met_inspeccion', '')).strip().upper()

    # Registrar herramienta en el catálogo de instrumentos si no existe (con savepoint atómico)
    if met_inspeccion:
        try:
            with transaction.atomic():
                if not herramientas.objects.filter(descripcion__iexact=met_inspeccion).exists():
                    herramientas.objects.create(descripcion=met_inspeccion)
        except Exception:
            pass

    try:
        with transaction.atomic():
            catalogo, _ = tblrec_catalogonp.objects.get_or_create(num_parte=num_parte)

            if tipo == 'MAX_MIN':
                min_raw = data.get('min_val')
                max_raw = data.get('max_val')

                if min_raw in (None, '') or max_raw in (None, ''):
                    return JsonResponse({
                        'success': False, 
                        'error': 'Debe ingresar tanto el valor inferior (mínimo) como el superior (máximo).'
                    }, status=400)

                try:
                    min_val = float(min_raw)
                    max_val = float(max_raw)
                except (ValueError, TypeError):
                    return JsonResponse({
                        'success': False, 
                        'error': 'Los valores de límite inferior y superior deben ser números válidos.'
                    }, status=400)

                if min_val > max_val:
                    return JsonResponse({
                        'success': False, 
                        'error': 'El valor inferior no puede ser mayor al valor superior.'
                    }, status=400)

                # Definición de rango/intervalo directo:
                # El valor inferior se guarda en la columna 'caracteristica',
                # el valor superior se guarda en la columna 'mas',
                # y la columna 'menos' queda vacía (None).
                caract_str = str(min_raw).strip()
                mas_val = float(max_val)
                menos_val = None
                categoria = 'MEDIBLE'

            elif tipo == 'VISUAL':
                desc = str(data.get('caracteristica', '')).strip()
                if not desc:
                    return JsonResponse({
                        'success': False, 
                        'error': 'La descripción de la característica visual no puede estar vacía.'
                    }, status=400)

                caract_str = desc
                mas_val = 0.0
                menos_val = 0.0
                categoria = 'VISUAL'
                if not met_inspeccion:
                    met_inspeccion = 'VISUAL'

            else:  # NOMINAL
                nom_raw = data.get('nominal')
                if nom_raw in (None, '') or str(nom_raw).strip() == '':
                    return JsonResponse({
                        'success': False, 
                        'error': 'El valor nominal es obligatorio.'
                    }, status=400)

                caract_str = str(nom_raw).strip()
                mas_raw = data.get('tolerancia_mas')
                menos_raw = data.get('tolerancia_menos')

                try:
                    mas_val = abs(float(mas_raw)) if mas_raw not in (None, '', 'N/A') else 0.0
                except (ValueError, TypeError):
                    mas_val = 0.0

                try:
                    menos_val = abs(float(menos_raw)) if menos_raw not in (None, '', 'N/A') else 0.0
                except (ValueError, TypeError):
                    menos_val = 0.0

                categoria = 'MEDIBLE'

            nueva_caract = tblrec_caracteristicas.objects.create(
                num_parte=catalogo,
                caracteristica=caract_str,
                mas=mas_val,
                menos=menos_val,
                met_inspeccion=met_inspeccion,
                categoria=categoria
            )

        return JsonResponse({
            'success': True,
            'message': 'Característica agregada y guardada correctamente.',
            'caracteristica': {
                'id': nueva_caract.id_caracteristica,
                'caracteristica': nueva_caract.caracteristica,
                'mas': nueva_caract.mas if nueva_caract.mas is not None else '',
                'menos': nueva_caract.menos if nueva_caract.menos is not None else '',
                'met_inspeccion': nueva_caract.met_inspeccion or '',
                'categoria': nueva_caract.categoria or 'MEDIBLE'
            }
        })

    except Exception as e:
        return JsonResponse({
            'success': False, 
            'error': f'Error al guardar característica en base de datos: {str(e)}'
        }, status=500)


def api_eliminar_np(request):
    """
    Vista POST/DELETE para eliminar un Número de Parte o la relación con un proveedor.
    Lógica de negocio normalizada:
    - Si se especifica proveedor: elimina únicamente el registro de tblrec_partprov para ese proveedor,
      conservando el catálogo maestro y las características del Número de Parte.
    - Si no se especifica proveedor: elimina completamente el N.P. de tblrec_caracteristicas,
      tblrec_partprov y tblrec_catalogonp.
    """
    if request.method not in ('POST', 'DELETE'):
        return HttpResponseNotAllowed(['POST', 'DELETE'])

    try:
        data = json.loads(request.body.decode('utf-8'))
    except (ValueError, UnicodeDecodeError):
        return JsonResponse({'success': False, 'error': 'Cuerpo JSON inválido.'}, status=400)

    num_parte = str(data.get('num_parte', '')).strip()
    proveedor = str(data.get('proveedor', '')).strip()

    if not num_parte:
        return JsonResponse({'success': False, 'error': 'El Número de Parte a eliminar es obligatorio.'}, status=400)

    try:
        with transaction.atomic():
            if proveedor:
                # Eliminar únicamente la relación específica con el proveedor en tblrec_partprov
                qs = tblrec_partprov.objects.filter(num_parte=num_parte, proveedor=proveedor)
                if not qs.exists():
                    qs = tblrec_partprov.objects.filter(num_parte=num_parte, proveedor__iexact=proveedor)
                qs.delete()
                mensaje = f'Se desasoció exitosamente el proveedor "{proveedor}" del Número de Parte "{num_parte}".'
            else:
                # Eliminación total del Número de Parte
                tblrec_caracteristicas.objects.filter(num_parte=num_parte).delete()
                tblrec_partprov.objects.filter(num_parte=num_parte).delete()
                tblrec_catalogonp.objects.filter(num_parte=num_parte).delete()
                mensaje = f'Se eliminó completamente el Número de Parte "{num_parte}" y todas sus reglas asociadas.'

        return JsonResponse({
            'success': True,
            'message': mensaje
        })
    except Exception as e:
        return JsonResponse({'success': False, 'error': f'Error al eliminar: {str(e)}'}, status=500)


def api_eliminar_proveedor(request):
    """
    Vista POST/DELETE para eliminar únicamente el proveedor de la tabla tblrec_partprov
    asociado a un Número de Parte, sin borrar el Número de Parte (tblrec_catalogonp)
    ni sus características (tblrec_caracteristicas).
    """
    if request.method not in ('POST', 'DELETE'):
        return HttpResponseNotAllowed(['POST', 'DELETE'])

    try:
        data = json.loads(request.body.decode('utf-8'))
    except (ValueError, UnicodeDecodeError):
        return JsonResponse({'success': False, 'error': 'Cuerpo JSON inválido.'}, status=400)

    num_parte = str(data.get('num_parte', '')).strip()
    proveedor = str(data.get('proveedor', '')).strip()

    if not num_parte:
        return JsonResponse({'success': False, 'error': 'El Número de Parte es obligatorio.'}, status=400)

    if not proveedor:
        return JsonResponse({'success': False, 'error': 'El Proveedor a eliminar es obligatorio.'}, status=400)

    try:
        with transaction.atomic():
            qs = tblrec_partprov.objects.filter(num_parte=num_parte, proveedor=proveedor)
            if not qs.exists():
                qs = tblrec_partprov.objects.filter(num_parte=num_parte, proveedor__iexact=proveedor)

            if not qs.exists():
                return JsonResponse({
                    'success': False,
                    'error': f'No se encontró el proveedor "{proveedor}" registrado para el Número de Parte "{num_parte}".'
                }, status=404)

            qs.delete()

        return JsonResponse({
            'success': True,
            'message': f'El proveedor "{proveedor}" fue eliminado exitosamente del Número de Parte "{num_parte}".'
        })
    except Exception as e:
        return JsonResponse({'success': False, 'error': f'Error al eliminar el proveedor: {str(e)}'}, status=500)


def api_evaluar_lote_skiplot(request):
    """
    Endpoint GET que consulta al motor Skip-Lot (ISO 2859-3) para evaluar si un lote
    debe inspeccionarse o saltarse directamente, calculando 'n' con C=0.
    """
    np = request.GET.get('np', '').strip()
    prov = request.GET.get('prov', '').strip()
    qty_str = request.GET.get('qty', '0').strip()

    if not np:
        return JsonResponse({'success': False, 'error': 'El Número de Parte (np) es requerido.'}, status=400)

    try:
        qty = int(qty_str)
    except (ValueError, TypeError):
        qty = 0

    partprov = tblrec_partprov.objects.filter(num_parte=np, proveedor=prov).first()
    if not partprov and prov:
        partprov = tblrec_partprov.objects.filter(num_parte=np, proveedor__iexact=prov).first()
    if not partprov:
        partprov = tblrec_partprov.objects.filter(num_parte=np).first()

    if not partprov:
        return JsonResponse({
            'success': False,
            'error': f'No se encontró configuración para el número de parte {np}.'
        }, status=404)

    from adm_numeros.services_skiplot import evaluar_lote_skiplot
    resultado = evaluar_lote_skiplot(partprov, cantidad_lote=qty)
    resultado['success'] = True
    return JsonResponse(resultado)


def sincronizar_fase_skiplot_por_dictamen(
    num_parte: str,
    proveedor: str,
    nuevo_estado: str,
    estado_anterior: str = ''
) -> dict:
    """
    Sincroniza la fase del ciclo Skip-Lot (tblrec_partprov.estado_skiplot) cuando se
    modifica el dictamen de un lote inspeccionado en el módulo de Reportes:
    - Si el nuevo dictamen es ACEPTADO (ej. cambia de RECHAZADO a ACEPTADO):
      cambia la fase de INTERRUMPIDO a SKIP_LOT (salteo activo).
    - Si el nuevo dictamen es RECHAZADO (ej. cambia de ACEPTADO a RECHAZADO):
      cambia la fase de SKIP_LOT a INTERRUMPIDO y reinicia los contadores de racha.
    """
    np_clean = (num_parte or '').strip()
    prov_clean = (proveedor or '').strip()
    nuevo_est = (nuevo_estado or '').strip().upper()

    if not np_clean:
        return {'actualizado': False, 'motivo': 'Número de parte vacío.'}

    partprov = None
    if prov_clean:
        partprov = tblrec_partprov.objects.filter(num_parte=np_clean, proveedor=prov_clean).first()
        if not partprov:
            partprov = tblrec_partprov.objects.filter(num_parte=np_clean, proveedor__iexact=prov_clean).first()
    if not partprov:
        partprov = tblrec_partprov.objects.filter(num_parte=np_clean).first()

    if not partprov:
        return {'actualizado': False, 'motivo': f'No se encontró configuración Skip-Lot para {np_clean}.'}

    fase_anterior = (partprov.estado_skiplot or 'CALIFICANDO').strip().upper()

    with transaction.atomic():
        if nuevo_est in ('ACEPTADO', 'APROBADO'):
            # Al modificar dictamen a ACEPTADO en reportes, pasar fase de INTERRUMPIDO a SKIP_LOT (salteo activo)
            partprov.skip_lot_habilitado = True
            partprov.skiplot_habilitado = True
            partprov.estado_skiplot = 'SKIP_LOT'
            partprov.save()
            return {
                'actualizado': True,
                'fase_anterior': fase_anterior,
                'fase_nueva': 'SKIP_LOT',
                'num_parte': np_clean,
                'proveedor': partprov.proveedor,
            }
        elif nuevo_est == 'RECHAZADO':
            # Al modificar dictamen a RECHAZADO en reportes, pasar fase de SKIP_LOT a INTERRUMPIDO y reiniciar racha
            partprov.skip_lot_habilitado = True
            partprov.skiplot_habilitado = True
            partprov.estado_skiplot = 'INTERRUMPIDO'
            partprov.lotes_consecutivos_aprobados = 0
            partprov.muestras_acumuladas_visual = 0
            partprov.save()
            return {
                'actualizado': True,
                'fase_anterior': fase_anterior,
                'fase_nueva': 'INTERRUMPIDO',
                'num_parte': np_clean,
                'proveedor': partprov.proveedor,
            }

    return {
        'actualizado': False,
        'fase_anterior': fase_anterior,
        'fase_nueva': partprov.estado_skiplot,
        'num_parte': np_clean,
        'proveedor': partprov.proveedor,
    }


