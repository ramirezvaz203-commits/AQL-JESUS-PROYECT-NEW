"""
=============================================================================
VISTAS: COLA DE PRIORIDADES ASIGNADAS - NIDEC AQL
=============================================================================
Gestiona la visualización de lotes confirmados por los auditores que se
encuentran pendientes o en proceso de inspección física AQL C=0, ordenados
estrictamente por prioridad (Urgentes = 1 primero) y fecha FIFO (DateT).
=============================================================================
"""

from django.utils import timezone
from django.shortcuts import render
from django.contrib.auth.decorators import login_required
from main.decorators import permiso_modulo_requerido
from listado_inspeccion.models import MaterialInspec, ColaInspeccion
from listado_inspeccion.utils import obtener_planta_usuario


@login_required(login_url='main:login')
@permiso_modulo_requerido('acceso_activar')
def prioridades_asignadas_view(request):
    """
    Renderiza la cola de inspección y prioridades asignadas.
    Consulta directamente la Base de Datos (ColaInspeccion) filtrando por la
    planta asignada al usuario (10 = Reynosa, 20 = Embraco Monterrey) para que
    sea 100% independiente de la sesión y visible para cualquier terminal de esa planta.
    """
    planta_usuario = obtener_planta_usuario(request.user)

    # 1. Consultar ítems activos en la cola desde la Base de Datos compartida
    items_cola = ColaInspeccion.objects.filter(
        estado__in=['PENDIENTE', 'EN_PROCESO']
    ).select_related('material')

    inspecciones_pendientes = []
    ids_procesados = set()
    inspecciones_proceso = request.session.get('inspecciones_proceso', {})

    for item in items_cola:
        original = item.material
        if not original and item.material_id_orig:
            original = MaterialInspec.objects.filter(pk=item.material_id_orig).first()

        id_principal = original.id if original else item.material_id_orig

        if not id_principal:
            continue

        if original and original.tipo is not None and original.tipo != planta_usuario:
            continue

        ids_procesados.add(str(id_principal))
        evaluadas = item.caracteristicas_evaluadas or []
        if not evaluadas:
            evaluadas = inspecciones_proceso.get(str(id_principal), {}).get('caracteristicas_evaluadas', []) or []

        inspecciones_pendientes.append({
            'IdPrincipal': id_principal,
            'IdSubItem': item.id_subitem or '',
            'FM_LPN': item.fecha_auditor or '',
            'DateT': original.DateT if original else None,
            'UOm': original.UOm if (original and original.UOm) else 'Each',
            'Item': (original.Item if original and original.Item else item.num_parte) or '',
            'SubT_Car': item.cantidad_confirmada or 0,
            'Supplier': original.Supplier if original else '',
            'Prioridad': original.Prioridad if (original and original.Prioridad) else 2,
            'Auditor': item.auditor or '',
            'EstadoCola': item.estado,
            'InspeccionIniciada': len(evaluadas) > 0,
            'CaracteristicasEvaluadasCount': len(evaluadas),
        })

    # 2. Respaldo por si hay ítems legacy en la sesión que aún no estaban en la BD
    items_sesion = request.session.get('items_auditados', {})
    for id_sesion, datos_sesion in items_sesion.items():
        if str(id_sesion) in ids_procesados or not str(id_sesion).isdigit():
            continue
        original = MaterialInspec.objects.filter(pk=int(id_sesion), tipo=planta_usuario).first()
        if original:
            evaluadas_sesion = inspecciones_proceso.get(str(original.id), {}).get('caracteristicas_evaluadas', []) or []
            inspecciones_pendientes.append({
                'IdPrincipal': original.id,
                'IdSubItem': datos_sesion.get('IdSubItem', ''),
                'FM_LPN': datos_sesion.get('FM_LPN', ''),
                'DateT': original.DateT,
                'UOm': original.UOm or 'Each',
                'Item': original.Item,
                'SubT_Car': datos_sesion.get('SubT_Car', 0),
                'Supplier': original.Supplier,
                'Prioridad': original.Prioridad or 2,
                'Auditor': 'Auditor',
                'EstadoCola': 'PENDIENTE',
                'InspeccionIniciada': len(evaluadas_sesion) > 0,
                'CaracteristicasEvaluadasCount': len(evaluadas_sesion),
            })

    # 3. Urgentes (Prioridad = 1) primero en la cola, el resto ordenados por fecha FIFO
    default_dt = timezone.now()
    inspecciones_pendientes.sort(
        key=lambda x: (0 if x.get('Prioridad') == 1 else 1, x.get('DateT') or default_dt)
    )

    # 3.1 Identificar números de parte con alerta de calidad activa configurada en adm_numparte
    items_unicos = {x['Item'].strip() for x in inspecciones_pendientes if x.get('Item')}
    partes_con_alerta = set()
    if items_unicos:
        from adm_numeros.models import tblrec_catalogonp, tblrec_partprov
        nps_catalogo = set(
            tblrec_catalogonp.objects.filter(
                num_parte__in=items_unicos,
                alerta_calidad=True
            ).values_list('num_parte', flat=True)
        )
        nps_partprov = set(
            tblrec_partprov.objects.filter(
                num_parte__num_parte__in=items_unicos,
                alerta_calidad=True
            ).values_list('num_parte__num_parte', flat=True)
        )
        partes_con_alerta = {str(np).strip().upper() for np in (nps_catalogo | nps_partprov)}

    for x in inspecciones_pendientes:
        np_item = (x.get('Item') or '').strip().upper()
        if np_item in partes_con_alerta:
            x['tiene_rechazo_previo'] = True
            x['lote_rechazado_previo'] = None
        else:
            x['tiene_rechazo_previo'] = False
            x['lote_rechazado_previo'] = None

    # 4. Métricas para las tarjetas informativas superiores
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
