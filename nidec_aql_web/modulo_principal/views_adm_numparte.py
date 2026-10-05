from django.shortcuts import render
from django.http import JsonResponse
import json
from modulo_principal.models import caracteristicas, PartProv, DescripcionComponente
from django.views.decorators.csrf import csrf_exempt

def agregar_num_parte_view(request):
    """
    Vista para el submódulo de agregar números de parte, características, etc.
    """
    return render(request, 'modulo_principal/adm_numparte.html', {})

def api_get_nps(request):
    # Obtener lista única de números de parte de PartProv
    nps = PartProv.objects.values_list('num_parte', flat=True).distinct()
    return JsonResponse({'nps': list(nps)})

def api_get_proveedores(request):
    np = request.GET.get('np', '')
    proveedores = PartProv.objects.filter(num_parte=np).values_list('proveedor', flat=True).distinct()
    return JsonResponse({'proveedores': list(proveedores)})

def api_get_detalles_np(request):
    np = request.GET.get('np', '')
    prov = request.GET.get('prov', '')
    
    part_prov = PartProv.objects.filter(num_parte=np, proveedor=prov).first()
    
    # Valores por defecto para campos
    descripcion = ""
    eco = ""
    aql_medible = ""
    aql_visual = ""
    
    if part_prov:
        aql_medible = part_prov.aql_actual_medible if part_prov.aql_actual_medible else ''
        aql_visual = part_prov.aql_actual_visual if part_prov.aql_actual_visual else ''

    desc_comp = DescripcionComponente.objects.filter(num_parte=np).first()
    if desc_comp:
        descripcion = desc_comp.descripcion if desc_comp.descripcion else ''
        eco = desc_comp.num_eco if desc_comp.num_eco else ''

    caracteristicas_gen = []
    caracteristicas_prov = []
    
    # 1. Características específicas del N_P
    # La tabla caracteristicas no tiene proveedor, por lo tanto ligamos al num_parte.
    caract_prov_db = caracteristicas.objects.filter(num_parte=np)

    for c in caract_prov_db:
        caracteristicas_prov.append({
            'caracteristica': c.caracteristica,
            'mas': c.mas if c.mas is not None else '',
            'menos': c.menos if c.menos is not None else '',
            'met_inspeccion': c.met_inspeccion if c.met_inspeccion else '',
            'categoria': c.categoria if c.categoria else ''
        })

    # 2. Características generales según la descripción del componente
    if descripcion:
        caract_gen_db = caracteristicas.objects.filter(num_parte=descripcion)
        for c in caract_gen_db:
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
            
            # Guardar o actualizar PartProv
            # Como las tablas tienen managed=False, este ORM save podría fallar si 
            # las columnas no coinciden con la BD. Lo dejamos esquematizado.
            part_prov, created = PartProv.objects.get_or_create(
                num_parte=num_parte,
                proveedor=proveedor,
                defaults={
                    'aql_actual_medible': float(aql_medible) if aql_medible else None,
                    'aql_actual_visual': float(aql_visual) if aql_visual else None,
                }
            )
            if not created:
                if aql_medible: part_prov.aql_actual_medible = float(aql_medible)
                if aql_visual: part_prov.aql_actual_visual = float(aql_visual)
                part_prov.save()

            # Guardar o actualizar DescripcionComponente
            desc_comp, created_desc = DescripcionComponente.objects.get_or_create(
                num_parte=num_parte,
                defaults={
                    'descripcion': descripcion,
                    'num_eco': int(eco) if eco and eco.isdigit() else None,
                    'proveedor': proveedor
                }
            )
            if not created_desc:
                desc_comp.descripcion = descripcion
                desc_comp.num_eco = int(eco) if eco and eco.isdigit() else None
                desc_comp.proveedor = proveedor
                desc_comp.save()
                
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
