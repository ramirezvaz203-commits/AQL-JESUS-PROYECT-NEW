from django.shortcuts import render
from django.shortcuts import render
from .models import Histrecibos

def listado_items(request):
    histrecibos = Histrecibos.objects.using('sqlserver').all()
    return render(request, 'app_listado/listado.html', {'histrecibos': histrecibos})