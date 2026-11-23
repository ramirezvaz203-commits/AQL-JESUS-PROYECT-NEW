"""
=============================================================================
VISTAS: LISTADO OPERATIVO DE MATERIALES EN ALMACÉN - NIDEC AQL
=============================================================================
Presenta los lotes recibidos correspondientes a la planta asignada al usuario
(tipo = 10 Reynosa o tipo = 20 Embraco Monterrey) que aún no han sido tomados
por ningún auditor, ordenados por prioridad (Urgente = 1) y antigüedad (DateT FIFO).
Al confirmar un lote (POST), lo registra en la tabla compartida `ColaInspeccion`
para ocultarlo inmediatamente en todas las terminales.
=============================================================================
"""

import random
from django.http import JsonResponse
from django.shortcuts import render, redirect
from django.urls import reverse
from django.contrib.auth.decorators import login_required
from django.views.decorators.cache import never_cache
from django.db.models import Case, When, Value, IntegerField, Q, Exists, OuterRef
from main.decorators import permiso_modulo_requerido
from listado_inspeccion.models import MaterialInspec, ColaInspeccion
from listado_inspeccion.utils import obtener_planta_usuario


@login_required(login_url='main:login')
@permiso_modulo_requerido('acceso_listado')
@never_cache
def listado_view(request):
    """
    Listado operativo de recepción filtrado por la planta asignada al usuario
    (10 = Reynosa, 20 = Embraco Monterrey).
    Los materiales confirmados por cualquier auditor se registran centralizadamente
    en ColaInspeccion (BD), quedando ocultos del listado para TODOS los usuarios y sesiones.
    """
    planta_usuario = obtener_planta_usuario(request.user)

    if request.method == 'POST':
        item_id = request.POST.get('item_id')
        fecha_m = request.POST.get('fecha_auditor')
        cantidad = request.POST.get('cantidad_auditor')

        if item_id is not None and str(item_id).strip().isdigit():
            int_id = int(str(item_id).strip())
            material_obj = MaterialInspec.objects.filter(pk=int_id, tipo=planta_usuario).first()

            if material_obj:
                try:
                    cant_val = int(cantidad) if cantidad is not None and str(cantidad).strip() else (material_obj.qty or 0)
                except (ValueError, TypeError):
                    cant_val = material_obj.qty or 0

                auditor_nombre = request.user.username if (request.user and request.user.is_authenticated) else 'Auditor'
                subitem_id = random.randint(100000, 999999)

                # Persistencia centralizada en Base de Datos (Independiente de sesión)
                ColaInspeccion.objects.update_or_create(
                    material=material_obj,
                    defaults={
                        'material_id_orig': material_obj.id,
                        'num_parte': (material_obj.Item or '').strip(),
                        'id_subitem': subitem_id,
                        'fecha_auditor': str(fecha_m).strip() if fecha_m else '',
                        'cantidad_confirmada': cant_val,
                        'auditor': auditor_nombre,
                        'estado': 'PENDIENTE',
                        'lote_capturado': '',
                        'uom_capturado': '',
                    }
                )

                # Mantener compatibilidad con sesión activa local
                if 'items_auditados' not in request.session:
                    request.session['items_auditados'] = {}
                request.session['items_auditados'][str(int_id)] = {
                    'FM_LPN': str(fecha_m).strip() if fecha_m else '',
                    'SubT_Car': cant_val,
                    'IdSubItem': subitem_id
                }
                request.session.modified = True

        url_prioridades = reverse('listado_inspeccion:prioridades')

        if request.headers.get('x-requested-with') == 'XMLHttpRequest':
            return JsonResponse({
                'status': 'success',
                'mensaje': 'Información guardada',
                'item_id': str(item_id) if item_id is not None else '',
                'redirect_url': url_prioridades,
            })

        return redirect('listado_inspeccion:prioridades')

    # Subconsulta SQL directa para excluir materiales que ya están en la cola activa
    en_cola_subquery = ColaInspeccion.objects.filter(
        Q(material_id=OuterRef('pk')) | Q(material_id_orig=OuterRef('pk')),
        estado__in=['PENDIENTE', 'EN_PROCESO']
    )

    # Solo números de parte de la planta asignada al usuario no asignados aún a la cola
    registros = MaterialInspec.objects.filter(tipo=planta_usuario).exclude(
        Exists(en_cola_subquery)
    ).annotate(
        es_urgente=Case(
            When(Prioridad=1, then=Value(0)),
            default=Value(1),
            output_field=IntegerField(),
        )
    ).order_by('es_urgente', 'DateT')

    item_seleccionado = request.GET.get('item_id')
    detalle = None

    if item_seleccionado is not None and str(item_seleccionado).strip().isdigit():
        detalle = registros.filter(pk=int(item_seleccionado)).first()

    context = {
        'registros': registros,
        'detalle': detalle,
        'planta_usuario': planta_usuario,
    }
    return render(request, 'listado_inspeccion/listado.html', context)
