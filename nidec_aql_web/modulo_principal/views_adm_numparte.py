from django.shortcuts import render
from django.http import JsonResponse
import json
from modulo_principal.models import caracteristicas, PartProv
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
    
    # Valores por defecto para campos que podrían no estar en el modelo aún
    descripcion = ""
    eco = ""
    aql_medible = ""
    aql_visual = ""
    
    if part_prov:
        # En caso de que estos campos se añadan después a PartProv
        descripcion = getattr(part_prov, 'descripcion', '')
        eco = getattr(part_prov, 'eco', '')
        aql_medible = part_prov.aql_actual_medible if part_prov.aql_actual_medible else ''
        aql_visual = part_prov.aql_actual_visual if part_prov.aql_actual_visual else ''

    # Aquí se simula la separación entre características generales y de proveedor.
    # Como el modelo actual 'caracteristicas' solo tiene 'num_parte' y 'categoria',
    # usaremos la 'categoria' para separarlas, o si tienes otro campo 'proveedor', se usaría.
    # Asumimos que categoria='general' es para generales, y categoria=prov es para específicas.
    caract_db = caracteristicas.objects.filter(num_parte=np)
    
    caracteristicas_gen = []
    caracteristicas_prov = []
    
    for c in caract_db:
        obj = {
            'caracteristica': c.caracteristica,
            'medible': c.mas if c.mas is not None else '', # Asumiendo uso de campos para mostrar
            'visual': c.menos if c.menos is not None else '' # Se puede ajustar según los campos reales
        }
        # Lógica provisional de separación:
        if c.categoria == 'general':
            caracteristicas_gen.append(obj)
        else:
            caracteristicas_prov.append(obj)
            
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
                # part_prov.descripcion = descripcion
                # part_prov.eco = eco
                part_prov.save()
                
            # Limpiar características existentes y guardar nuevas (ejemplo simple)
            # caracteristicas.objects.filter(num_parte=num_parte).delete()
            
            # Guardar características_gen
            for c in caracteristicas_gen:
                # caracteristicas.objects.create(
                #     num_parte=num_parte,
                #     caracteristica=c['caracteristica'],
                #     categoria='general',
                #     mas=float(c['medible']) if c['medible'] else None,
                #     menos=float(c['visual']) if c['visual'] else None
                # )
                pass
                
            # Guardar características_prov
            for c in caracteristicas_prov:
                # caracteristicas.objects.create(
                #     num_parte=num_parte,
                #     caracteristica=c['caracteristica'],
                #     categoria=proveedor,
                #     mas=float(c['medible']) if c['medible'] else None,
                #     menos=float(c['visual']) if c['visual'] else None
                # )
                pass
                
            return JsonResponse({'success': True})
        except Exception as e:
            return JsonResponse({'success': False, 'error': str(e)})
    
    return JsonResponse({'success': False, 'error': 'Invalid method'})
