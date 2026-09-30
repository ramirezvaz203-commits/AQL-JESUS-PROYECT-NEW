from django.shortcuts import render
from modulo_principal.models import caracteristicas

def agregar_num_parte_view(request):
    """
    Vista para el submódulo de agregar números de parte, características, etc.
    """
    if request.method == 'POST':
        # Por ahora solo preparamos la vista, la lógica de guardado 
        # se implementará según las columnas indicadas en la base.
        pass
    
    # Podríamos cargar características existentes si es necesario
    lista_caracteristicas = caracteristicas.objects.all()[:50] # Ejemplo
    
    context = {
        'caracteristicas': lista_caracteristicas
    }
    return render(request, 'modulo_principal/agregar_num_parte.html', context)
