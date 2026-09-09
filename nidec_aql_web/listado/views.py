from django.shortcuts import render

def listado_view(request):
    return render(request, 'listado/listado.html')
