from datetime import datetime
from django.utils import timezone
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
            
        original = MaterialInspec.objects.filter(pk=id_principal, tipo=10).first()

        if original:
            # 3. Ensamblamos la fila combinando la Base de Datos y la Sesión
            inspecciones_pendientes.append({
                'IdPrincipal': original.id,             # De la BD
                'IdSubItem': datos_temp.get('IdSubItem', ''),   # De la sesión
                'FM_LPN': datos_temp.get('FM_LPN', ''),         # De la sesión (Auditor)
                'DateT': original.DateT,                # De la BD
                'UOm': original.UOm,                    # Fijo o extraído de un campo UOM
                'Item': original.Item,                  # De la BD
                'SubT_Car': datos_temp.get('SubT_Car', 0),      # De la sesión (Auditor)
                'Supplier': original.Supplier,
                'Prioridad': original.Prioridad         # De la BD
            })

    # Urgentes (Prioridad = 1) primero en la cola, el resto ordenados por fecha
    default_dt = timezone.now()
    inspecciones_pendientes.sort(
        key=lambda x: (0 if x.get('Prioridad') == 1 else 1, x.get('DateT') or default_dt)
    )
    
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
