from django.shortcuts import render
from registro_inspeccion.models import RegistroInspeccion

def listado_registros_view(request):
    # 1. Traer todos los registros por defecto, ordenados por los más recientes
    registros = RegistroInspeccion.objects.all().order_by('-fecha', '-hora_inspeccion')

    # 2. Capturar los valores ingresados en los filtros de la interfaz
    f_lote = request.GET.get('lote', '')
    f_inspector = request.GET.get('inspector', '')
    f_or = request.GET.get('num_or', '')

    # 3. Aplicar filtros de base de datos de forma dinámica
    if f_lote:
        registros = registros.filter(lote__icontains=f_lote)
    if f_inspector:
        registros = registros.filter(inspector__icontains=f_inspector)
    if f_or:
        registros = registros.filter(num_or__icontains=f_or)

    # 4. Enviar datos y mantener el texto de los filtros en las cajas de búsqueda
    context = {
        'registros': registros,
        'f_lote': f_lote,
        'f_inspector': f_inspector,
        'f_or': f_or,
    }
    
    return render(request, 'registro_inspeccion/listado_registros.html', context)
# Create your views here.
