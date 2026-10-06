from django.shortcuts import render
from django.http import JsonResponse
import json
from modulo_principal.models import ReporteGeneralInspeccion, caracteristicas, PartProv, DescripcionComponente
from django.db.models import F
from django.views.decorators.csrf import csrf_exempt

def agregar_num_parte_view(request):
    """
    Vista para el submódulo de agregar números de parte, características, etc.
    """
    return render(request, 'modulo_principal/adm_numparte.html', {})

def api_get_nps(request):
    # Obtener lista única de números de parte desde la vista
    nps = ReporteGeneralInspeccion.objects.values_list('num_parte', flat=True).distinct()
    return JsonResponse({'nps': list(nps)})

def api_get_proveedores(request):
    np = request.GET.get('np', '')
    proveedores = ReporteGeneralInspeccion.objects.filter(num_parte=np).exclude(proveedor__isnull=True).values_list('proveedor', flat=True).distinct()
    return JsonResponse({'proveedores': list(proveedores)})

def api_get_detalles_np(request):
    np = request.GET.get('np', '')
    prov = request.GET.get('prov', '')
    
    query = ReporteGeneralInspeccion.objects.filter(num_parte=np)
    if prov:
        query = query.filter(proveedor=prov)
        
    registros = list(query)
    
    descripcion = ""
    eco = ""
    aql_medible = ""
    aql_visual = ""
    caracteristicas_prov = []
    
    if registros:
        primer = registros[0]
        descripcion = primer.descripcion if primer.descripcion else ''
        eco = primer.num_eco if primer.num_eco else ''
        aql_medible = primer.aql_actual_medible if primer.aql_actual_medible else ''
        aql_visual = primer.aql_actual_visual if primer.aql_actual_visual else ''
        
        vistas_caract = set()
        for r in registros:
            if r.caracteristica and r.caracteristica not in vistas_caract:
                vistas_caract.add(r.caracteristica)
                caracteristicas_prov.append({
                    'caracteristica': r.caracteristica,
                    'mas': r.mas if r.mas is not None else '',
                    'menos': r.menos if r.menos is not None else '',
                    'met_inspeccion': r.met_inspeccion if r.met_inspeccion else '',
                    'categoria': r.categoria if r.categoria else ''
                })

    caracteristicas_gen = []
    if descripcion:
        # Buscar todas las características que compartan la misma descripción, sin importar el número de parte
        caract_gen_db = ReporteGeneralInspeccion.objects.filter(descripcion=descripcion)
        vistas_caract_gen = set()
        for c in caract_gen_db:
            if c.caracteristica and c.caracteristica not in vistas_caract_gen:
                vistas_caract_gen.add(c.caracteristica)
                caracteristicas_gen.append({
                    'caracteristica': c.caracteristica,
                    'mas': c.mas if c.mas is not None else '',
                    'menos': c.menos if c.menos is not None else '',
                    'met_inspeccion': c.met_inspeccion if c.met_inspeccion else '',
                    'categoria': c.categoria if c.categoria else ''
                })
            
    return JsonResponse({
        'descripcion': descripcion,
        'eco': eco,
        'aql_medible': aql_medible,
        'aql_visual': aql_visual,
        'caracteristicas_gen': caracteristicas_gen,
        'caracteristicas_prov': caracteristicas_prov
    })

def api_guardar_np(request):
    if request.method == 'POST':
        try:
            data = json.loads(request.body)
            modo = data.get('modo')
            num_parte = data.get('num_parte')
            proveedor = data.get('proveedor')
            descripcion = data.get('descripcion')
            eco = data.get('eco')
            aql_medible = data.get('aql_medible')
            aql_visual = data.get('aql_visual')
            caracteristicas_prov = data.get('caracteristicas_prov', [])
            caracteristicas_gen = data.get('caracteristicas_gen', [])
            
            # Guardar o actualizar PartProv usando filter().update() para prevenir errores
            # si existen filas duplicadas en la tabla y para manejar de forma segura 
            # la tabla sin clave primaria compuesta en Django.
            part_provs = PartProv.objects.filter(num_parte=num_parte, proveedor=proveedor)
            
            nuevo_aql_m = float(aql_medible) if aql_medible else None
            nuevo_aql_v = float(aql_visual) if aql_visual else None
            
            if part_provs.exists():
                # Actualizar si cambió medible
                medibles_a_actualizar = part_provs.exclude(aql_actual_medible=nuevo_aql_m)
                if medibles_a_actualizar.exists():
                    medibles_a_actualizar.update(
                        aql_original_medible=F('aql_actual_medible'),
                        aql_actual_medible=nuevo_aql_m
                    )
                
                # Actualizar si cambió visual
                visuales_a_actualizar = part_provs.exclude(aql_actual_visual=nuevo_aql_v)
                if visuales_a_actualizar.exists():
                    visuales_a_actualizar.update(
                        aql_original_visual=F('aql_actual_visual'),
                        aql_actual_visual=nuevo_aql_v
                    )
            else:
                PartProv.objects.create(
                    num_parte=num_parte,
                    proveedor=proveedor,
                    aql_actual_medible=nuevo_aql_m,
                    aql_actual_visual=nuevo_aql_v,
                )

            # Guardar o actualizar DescripcionComponente
            desc_comp_qs = DescripcionComponente.objects.filter(num_parte=num_parte)
            num_eco_val = int(eco) if eco and eco.isdigit() else None
            if desc_comp_qs.exists():
                desc_comp_qs.update(
                    descripcion=descripcion,
                    num_eco=num_eco_val,
                    proveedor=proveedor
                )
            else:
                DescripcionComponente.objects.create(
                    num_parte=num_parte,
                    descripcion=descripcion,
                    num_eco=num_eco_val,
                    proveedor=proveedor
                )
                
            # Guardar características_gen (si la descripción es la llave para las generales)
            for c in caracteristicas_gen:
                # caracteristicas.objects.create(
                #     num_parte=descripcion,
                #     caracteristica=c['caracteristica'],
                #     mas=float(c['mas']) if c['mas'] else None,
                #     menos=float(c['menos']) if c['menos'] else None,
                #     met_inspeccion=c['met_inspeccion'],
                #     categoria=c['categoria']
                # )
                pass
                
            # Guardar características_prov
            for c in caracteristicas_prov:
                # caracteristicas.objects.create(
                #     num_parte=num_parte,
                #     caracteristica=c['caracteristica'],
                #     mas=float(c['mas']) if c['mas'] else None,
                #     menos=float(c['menos']) if c['menos'] else None,
                #     met_inspeccion=c['met_inspeccion'],
                #     categoria=c['categoria']
                # )
                pass
                
            return JsonResponse({'success': True})
        except Exception as e:
            return JsonResponse({'success': False, 'error': str(e)})
    
    return JsonResponse({'success': False, 'error': 'Invalid method'})
