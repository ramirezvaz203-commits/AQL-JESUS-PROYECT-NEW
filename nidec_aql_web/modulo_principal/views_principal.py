from django.shortcuts import render
from listado.models import MaterialInspec
def prioridades_asignadas_view(request):
    items_auditados = request.session.get('items_auditados', {})
    inspecciones_pendientes = []

    for id_principal_str, datos_temp in items_auditados.items():
        original = MaterialInspec.objects.filter(pk=id_principal_str).first()

        if original:
            # 3. Ensamblamos la fila combinando la Base de Datos y la Sesión
            inspecciones_pendientes.append({
                'IdPrincipal': original.id,             # De la BD
                'IdSubItem': datos_temp['IdSubItem'],   # De la sesión
                'FM_LPN': datos_temp['FM_LPN'],         # De la sesión (Auditor)
                'DateT': original.DateT,                # De la BD
                'UOm': original.UOm,                          # Fijo o extraído de un campo UOM
                'Item': original.Item,                  # De la BD
                'SubT_Car': datos_temp['SubTcar'],      # De la sesión (Auditor)
                'Supplier': original.Supplier           # De la BD
            })

    return render(request, 'modulo_principal/prioridades_asignadas.html', {
        'inspecciones': inspecciones_pendientes
    })