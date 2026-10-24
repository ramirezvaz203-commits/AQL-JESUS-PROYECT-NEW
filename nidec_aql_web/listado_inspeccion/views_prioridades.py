from django.shortcuts import render
from django.contrib.auth.decorators import login_required
from main.decorators import permiso_modulo_requerido
from listado_inspeccion.models import MaterialInspec


@login_required(login_url='main:login')
@permiso_modulo_requerido('acceso_activar')
def prioridades_asignadas_view(request):
    items_auditados = request.session.get('items_auditados', {})
    inspecciones_pendientes = []

    for id_principal, datos_temp in items_auditados.items():

        if not str(id_principal).isdigit():
            continue
            
        original = MaterialInspec.objects.filter(pk=id_principal).first()

        if original:
            # 3. Ensamblamos la fila combinando la Base de Datos y la Sesión
            inspecciones_pendientes.append({
                'IdPrincipal': original.id,             # De la BD
                'IdSubItem': datos_temp['IdSubItem'],   # De la sesión
                'FM_LPN': datos_temp['FM_LPN'],         # De la sesión (Auditor)
                'DateT': original.DateT,                # De la BD
                'UOm': original.UOm,                    # Fijo o extraído de un campo UOM
                'Item': original.Item,                  # De la BD
                'SubT_Car': datos_temp['SubT_Car'],      # De la sesión (Auditor)
                'Supplier': original.Supplier,
                'Prioridad': original.Prioridad         # De la BD
            })
    inspecciones_pendientes.reverse()  # Para mostrar primero las más recientes
    
    # Métricas para las tarjetas informativas superiores
    total_pendientes = len(inspecciones_pendientes)
    total_urgentes = sum(1 for x in inspecciones_pendientes if x.get('Prioridad') == 1)
    total_normales = sum(1 for x in inspecciones_pendientes if x.get('Prioridad') != 1)

    context = {
        'inspecciones_pendientes': inspecciones_pendientes,
        'total_pendientes': total_pendientes,
        'total_urgentes': total_urgentes,
        'total_normales': total_normales,
    }
    return render(request, 'listado_inspeccion/prioridades_asignadas.html', context)
