from django.shortcuts import render
from listado.models import MaterialInspec

def listado_view(request):
#Mostrar todos los registros de la tabla MaterialInspec ordenados por DateT
    registros = MaterialInspec.objects.all().order_by('DateT')

    item_seleccionado = request.GET.get('item_id')
    detalle = None

    if item_seleccionado:
        detalle = MaterialInspec.objects.filter(pk=item_seleccionado).first()

    context = {'registros': registros, 'detalle': detalle}

    return render(request, 'listado/listado.html', context)

def listado_items(request, item_id):
    pass 
"""try:
        item = MaterialInspec.objects.get(id=item_id)
    except MaterialInspec.DoesNotExist:
        item = None

    context = {'item': item}
    return render(request, 'listado/listado_items.html', context)"""