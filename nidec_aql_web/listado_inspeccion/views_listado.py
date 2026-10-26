from django.http import JsonResponse
from django.shortcuts import render, redirect
from django.contrib.auth.decorators import login_required
from django.views.decorators.cache import never_cache
from django.db.models import Case, When, Value, IntegerField
from main.decorators import permiso_modulo_requerido
from listado_inspeccion.models import MaterialInspec
import random


@login_required(login_url='main:login')
@permiso_modulo_requerido('acceso_listado')
@never_cache
def listado_view(request):
    if 'items_auditados' not in request.session:
        request.session['items_auditados'] = {}

    if request.method == 'POST':
        item_id = request.POST.get('item_id')
        fecha_m = request.POST.get('fecha_auditor')
        cantidad = request.POST.get('cantidad_auditor')
        
        # Guardamos en la sesión en lugar de la base de datos
        # Usamos item_id como llave (string) para acceder fácilmente después
        if item_id is not None and str(item_id).strip():
            str_id = str(item_id).strip()
            request.session['items_auditados'][str_id] = {
                'FM_LPN': fecha_m,
                'SubT_Car': int(cantidad),
                'IdSubItem': random.randint(100000, 999999) # ID generado por sistema
            }
            request.session.modified = True # Obligatorio para que Django guarde diccionarios anidados

        # NUEVO: Si la petición viene de JavaScript (Fetch/AJAX), respondemos con JSON
        if request.headers.get('x-requested-with') == 'XMLHttpRequest':
            return JsonResponse({
                'status': 'success',
                'mensaje': 'Información guardada',
                'item_id': str(item_id) if item_id is not None else ''
            })
        
        return redirect('listado_inspeccion:listado')

    diccionario_temp = request.session.get('items_auditados', {})

    ids_procesados = [int(k) for k in diccionario_temp.keys() if str(k).isdigit()]
   
    # Solo números de parte de Reynosa (tipo = 10)
    # Urgente (Prioridad = 1) primero, el resto ordenados por fecha
    registros = MaterialInspec.objects.filter(tipo=10).exclude(pk__in=ids_procesados).annotate(
        es_urgente=Case(
            When(Prioridad=1, then=Value(0)),
            default=Value(1),
            output_field=IntegerField(),
        )
    ).order_by('es_urgente', 'DateT')

    item_seleccionado = request.GET.get('item_id')
    detalle = None

    if (item_seleccionado is not None and 
            str(item_seleccionado).strip().isdigit() and 
            int(item_seleccionado) not in ids_procesados):
        detalle = MaterialInspec.objects.filter(pk=int(item_seleccionado), tipo=10).first()

    context = {'registros': registros, 'detalle': detalle}
    return render(request, 'listado_inspeccion/listado.html', context)

