from django.shortcuts import render,redirect
from listado.models import MaterialInspec
import random

def listado_view(request):
    if 'items_auditados' not in request.session:
        request.session['items_auditados'] = {}

    if request.method == 'POST':
        item_id = request.POST.get('item_id')
        fecha_m = request.POST.get('fecha_auditor')
        cantidad = request.POST.get('cantidad_auditor')
        
        # Guardamos en la sesión en lugar de la base de datos
        # Usamos item_id como llave (string) para acceder fácilmente después
        request.session['items_auditados'][str(item_id)] = {
            'FM_LPN': fecha_m,
            'SubT_Car': int(cantidad),
            'IdSubItem': random.randint(100000, 999999) # ID generado por sistema
        }
        request.session.modified = True # Obligatorio para que Django guarde diccionarios anidados
        
        return redirect('listado:inicio')

    # 3. CARGA DE LA LISTA Y EXCLUSIÓN
    # Extraemos los IDs que el auditor ya procesó en esta sesión
    ids_procesados = list(request.session['items_auditados'].keys())    


#Mostrar todos los registros de la tabla MaterialInspec ordenados por DateT
    registros = MaterialInspec.objects.exclude(pk__in=ids_procesados).order_by('DateT')

    item_seleccionado = request.GET.get('item_id')
    detalle = None

    if item_seleccionado and str(item_seleccionado) not in ids_procesados:
        detalle = MaterialInspec.objects.filter(pk=item_seleccionado).first()

    context = {'registros': registros, 'detalle': detalle}

    return render(request, 'listado/listado.html', context)

 