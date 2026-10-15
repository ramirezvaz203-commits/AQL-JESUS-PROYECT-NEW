"""
=============================================================================
VISTAS: ADMINISTRACIÓN DE NÚMEROS DE PARTE - NIDEC AQL
Módulo de captura unificada de componentes, AQL, reglas de Skip Lot y características.
=============================================================================
"""

from django.shortcuts import render
from django.http import JsonResponse, HttpResponseBadRequest, HttpResponseNotAllowed
from django.db import transaction
from django.views.decorators.csrf import ensure_csrf_cookie
from django.views.decorators.http import require_http_methods
import json

from modulo_principal.models import caracteristicas, herramientas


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

    return render(request, 'modulo_principal/adm_numparte.html', {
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


def api_get_nps(request):
    """
    Devuelve la lista única y ordenada de Números de Parte registrados en el maestro.
    Utilizado para el autocompletado del buscador en el panel izquierdo.
    """
    try:
        nps = (
            caracteristicas.objects
            .exclude(num_parte__isnull=True)
            .exclude(num_parte='')
            .values_list('num_parte', flat=True)
            .distinct()
            .order_by('num_parte')
        )
        return JsonResponse({'success': True, 'nps': list(nps)})
    except Exception as e:
        return JsonResponse({'success': False, 'error': str(e)}, status=500)


def api_get_proveedores(request):
    """
    Devuelve la lista de proveedores asociados a un Número de Parte específico.
    """
    np = request.GET.get('np', '').strip()
    if not np:
        return JsonResponse({'success': True, 'proveedores': []})

    try:
        proveedores = (
            caracteristicas.objects
            .filter(num_parte=np)
            .exclude(proveedor__isnull=True)
            .exclude(proveedor='')
            .values_list('proveedor', flat=True)
            .distinct()
            .order_by('proveedor')
        )
        return JsonResponse({'success': True, 'proveedores': list(proveedores)})
    except Exception as e:
        return JsonResponse({'success': False, 'error': str(e)}, status=500)


def api_get_detalles_np(request):
    """
    Vista GET que devuelve un JsonResponse con los datos actuales del N.P.
    (General/ECO, AQL Medible y Visual, Reglas de Skip Lot y la lista de Características).
    """
    np = request.GET.get('np', '').strip()
    prov = request.GET.get('prov', '').strip()

    if not np:
        return JsonResponse({
            'success': False, 
            'error': 'El parámetro de Número de Parte (np) es requerido.'
        }, status=400)

    try:
        query = caracteristicas.objects.filter(num_parte=np)
        if prov:
            query = query.filter(proveedor=prov)

        registros = list(query)

        # Si no se encontró registro con el proveedor específico, intentar consultar por NP solo
        if not registros and prov:
            registros = list(caracteristicas.objects.filter(num_parte=np))

        if not registros:
            # Número de Parte no registrado aún: devolver estructura base para nuevo registro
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
                'meta_lotes': '',
                'lotes_saltar': '',
                'caracteristicas': []
            })

        primer = registros[0]
        descripcion = primer.descripcion or ''
        eco = primer.num_eco if primer.num_eco is not None else ''
        aql_medible = primer.aql_actual_medible if primer.aql_actual_medible is not None else ''
        aql_visual = primer.aql_actual_visual if primer.aql_actual_visual is not None else ''
        proveedor_actual = primer.proveedor or prov

        # Leer reglas de Skip Lot del modelo maestro
        skip_lot_habilitado = bool(getattr(primer, 'skip_lot_habilitado', False))
        meta_lotes = getattr(primer, 'meta_lotes', None)
        lotes_saltar = getattr(primer, 'lotes_saltar', None)

        # Extraer características registradas (evitando duplicados en la lista devuelta)
        caracteristicas_lista = []
        vistas = set()

        for r in registros:
            caract_nombre = (r.caracteristica or '').strip()
            if caract_nombre and caract_nombre not in vistas:
                vistas.add(caract_nombre)
                caracteristicas_lista.append({
                    'caracteristica': caract_nombre,
                    'mas': r.mas if r.mas is not None else '',
                    'menos': r.menos if r.menos is not None else '',
                    'met_inspeccion': r.met_inspeccion or '',
                    'categoria': r.categoria or 'MEDIBLE'
                })

        return JsonResponse({
            'success': True,
            'encontrado': True,
            'num_parte': primer.num_parte or np,
            'proveedor': proveedor_actual,
            'descripcion': descripcion,
            'eco': eco,
            'aql_medible': aql_medible,
            'aql_visual': aql_visual,
            'skip_lot_habilitado': skip_lot_habilitado,
            'meta_lotes': meta_lotes if meta_lotes is not None else '',
            'lotes_saltar': lotes_saltar if lotes_saltar is not None else '',
            'caracteristicas': caracteristicas_lista,
            # Compatibilidad con variables previas
            'caracteristicas_prov': caracteristicas_lista,
            'caracteristicas_gen': caracteristicas_lista
        })

    except Exception as e:
        return JsonResponse({'success': False, 'error': str(e)}, status=500)


def api_guardar_np(request):
    """
    Vista POST/PUT que recibe el JSON unificado del frontend y actualiza o registra
    el modelo maestro del Número de Parte en la base de datos en una sola transacción atómica,
    previniendo errores de captura, inconsistencias y datos huérfanos.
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
    meta_lotes = data.get('meta_lotes')
    lotes_saltar = data.get('lotes_saltar')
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

    try:
        meta_lotes_val = int(meta_lotes) if skip_lot_habilitado and meta_lotes not in (None, '') and str(meta_lotes).strip().isdigit() else None
    except (ValueError, TypeError):
        meta_lotes_val = None

    try:
        lotes_saltar_val = int(lotes_saltar) if skip_lot_habilitado and lotes_saltar not in (None, '') and str(lotes_saltar).strip().isdigit() else None
    except (ValueError, TypeError):
        lotes_saltar_val = None

    # Validación de reglas de Skip Lot: prohibir 0 o valores no positivos
    if skip_lot_habilitado:
        if meta_lotes_val is None or meta_lotes_val <= 0:
            return JsonResponse({
                'success': False, 
                'error': 'La Meta de lotes debe ser un número entero mayor a 0 cuando Skip Lot está habilitado.'
            }, status=400)

        if lotes_saltar_val is None or lotes_saltar_val <= 0:
            return JsonResponse({
                'success': False, 
                'error': 'Los Lotes a saltar deben ser un número entero mayor a 0 cuando Skip Lot está habilitado. Si no se omitirán lotes, deshabilite la casilla de Skip Lot.'
            }, status=400)

    try:
        # Transacción unificada: todo se ejecuta o se hace rollback completo en caso de falla
        with transaction.atomic():
            # 1. Eliminar registros previos para esta combinación exacta de (num_parte, proveedor)
            # Esto previene datos huérfanos y desincronización de características obsoletas
            caracteristicas.objects.filter(num_parte=num_parte, proveedor=proveedor).delete()

            # 2. Filtrar características con contenido válido
            caracteristicas_validas = [
                c for c in caracteristicas_lista 
                if isinstance(c, dict) and str(c.get('caracteristica', '')).strip()
            ]

            if caracteristicas_validas:
                nuevos_registros = []
                for item in caracteristicas_validas:
                    caract_texto = str(item.get('caracteristica', '')).strip()
                    met_inspeccion = str(item.get('met_inspeccion', '')).strip().upper()
                    categoria = str(item.get('categoria', 'MEDIBLE')).strip() or 'MEDIBLE'

                    # Si el supervisor escribió una nueva herramienta, registrarla en el catálogo
                    if met_inspeccion and not herramientas.objects.filter(descripcion__iexact=met_inspeccion).exists():
                        try:
                            herramientas.objects.create(descripcion=met_inspeccion)
                        except Exception:
                            pass

                    # Conversión segura de tolerancia más/menos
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
                        caracteristicas(
                            num_parte=num_parte,
                            proveedor=proveedor,
                            descripcion=descripcion,
                            num_eco=num_eco_val,
                            aql_actual_medible=aql_medible_val,
                            aql_actual_visual=aql_visual_val,
                            skip_lot_habilitado=skip_lot_habilitado,
                            meta_lotes=meta_lotes_val,
                            lotes_saltar=lotes_saltar_val,
                            caracteristica=caract_texto,
                            mas=mas_val,
                            menos=menos_val,
                            met_inspeccion=met_inspeccion,
                            categoria=categoria
                        )
                    )

                caracteristicas.objects.bulk_create(nuevos_registros)
            else:
                # 3. Si no hay características de inspección definidas, guardar al menos un registro maestro
                # para que persistan el Número de Parte, Descripción, ECO, AQL y reglas de Skip Lot
                caracteristicas.objects.create(
                    num_parte=num_parte,
                    proveedor=proveedor,
                    descripcion=descripcion,
                    num_eco=num_eco_val,
                    aql_actual_medible=aql_medible_val,
                    aql_actual_visual=aql_visual_val,
                    skip_lot_habilitado=skip_lot_habilitado,
                    meta_lotes=meta_lotes_val,
                    lotes_saltar=lotes_saltar_val,
                    caracteristica=None,
                    mas=None,
                    menos=None,
                    met_inspeccion=None,
                    categoria=None
                )

        return JsonResponse({
            'success': True,
            'message': f'Configuración de {num_parte} ({proveedor}) guardada exitosamente.'
        })

    except Exception as e:
        return JsonResponse({'success': False, 'error': f'Error al guardar en base de datos: {str(e)}'}, status=500)


def api_eliminar_np(request):
    """
    Vista POST/DELETE para eliminar un Número de Parte (y su proveedor específico si se proporciona)
    en una sola transacción atómica segura.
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
            filtro = caracteristicas.objects.filter(num_parte=num_parte)
            if proveedor:
                filtro = filtro.filter(proveedor=proveedor)

            total_eliminados, _ = filtro.delete()

        return JsonResponse({
            'success': True,
            'message': f'Se eliminaron {total_eliminados} registros asociados al Número de Parte {num_parte}.'
        })
    except Exception as e:
        return JsonResponse({'success': False, 'error': f'Error al eliminar: {str(e)}'}, status=500)
