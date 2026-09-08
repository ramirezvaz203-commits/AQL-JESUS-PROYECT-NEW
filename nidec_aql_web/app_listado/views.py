from django.shortcuts import render, redirect
from django.db import connection
from django.contrib import messages

def panel_listado(request):
    # 1. PROCESAR EL GUARDADO (Si el usuario dio clic al botón Guardar)
    if request.method == 'POST':
        item_id = request.POST.get('item_id') # Lo enviamos oculto desde el HTML
        fecha_auditor = request.POST.get('fecha_auditor')
        cantidad_auditor = request.POST.get('cantidad_auditor')
        
        with connection.cursor() as cursor:
            # Hacemos el UPDATE. Al llenar FechaAuditoria, dejará de ser NULL
            consulta_update = """
                UPDATE [Almacen].[tblrec_Histrecibos]
                SET FechaAuditoria = %s, CantidadAuditoria = %s
                WHERE id_material = %s
            """
            cursor.execute(consulta_update, [fecha_auditor, cantidad_auditor, item_id])
            
        messages.success(request, "Información validada y guardada exitosamente.")
        # Redirigimos a la misma página pero limpia (esto recargará la lista izquierda)
        return redirect('panel_listado') 

    # 2. CARGAR LA PÁGINA (GET)
    item_seleccionado_id = request.GET.get('item_id') # Revisa si la URL tiene un ?item_id=X
    registros = []
    detalle = None

    with connection.cursor() as cursor:
        # A) Cargar siempre la lista izquierda (SOLO los que tienen FechaAuditoria en NULL)
        consulta_lista = """
            SELECT id_material, Item, [Date] 
            FROM [Almacen].[tblrec_Histrecibos]
            ORDER BY [Date] ASC
        """
        cursor.execute(consulta_lista)
        columnas_lista = [col[0] for col in cursor.description]
        registros = [dict(zip(columnas_lista, fila)) for fila in cursor.fetchall()]

        # B) Si el auditor dio clic a un ítem, cargar su detalle para la derecha
        if item_seleccionado_id:
            consulta_detalle = """
                SELECT id_material, Item, Supplier, [Date], Quantity 
                FROM [Almacen].[tblrec_Histrecibos] 
                WHERE id_material = %s
            """
            cursor.execute(consulta_detalle, [item_seleccionado_id])
            fila = cursor.fetchone()
            
            if fila:
                columnas_detalle = [col[0] for col in cursor.description]
                detalle = dict(zip(columnas_detalle, fila))

    # Enviamos ambas cosas (la lista y el detalle) al mismo HTML
    return render(request, 'app_listado/listado.html', {
        'registros': registros, 
        'detalle': detalle
    })