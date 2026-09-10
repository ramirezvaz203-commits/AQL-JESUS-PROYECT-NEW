from django.shortcuts import render
from listado.models import MaterialInspec

def listado_view(request):

    registros = MaterialInspec.objects.all().order_by('DateT')

    context = {'registros': registros}

    return render(request, 'listado/listado.html', context)

def listado_items(request, item_id):
    pass 
"""try:
        item = MaterialInspec.objects.get(id=item_id)
    except MaterialInspec.DoesNotExist:
        item = None

    context = {'item': item}
    return render(request, 'listado/listado_items.html', context)"""