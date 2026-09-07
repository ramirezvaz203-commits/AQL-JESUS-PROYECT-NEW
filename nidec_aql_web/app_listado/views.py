from django.shortcuts import render, redirect
from django.db import connection
from django.contrib import messages

# Create your views here.

#--- Listado de registros de recibos ---#
def listado(request):
    # Abrimos la conexión nativa a SQL Server
    with connection.cursor() as cursor:
        # El ORDER BY Date ASC asegura que el más reciente (fecha mayor) quede al final del listado
        consulta = """
            SELECT id_material, Item, [Date] 
            FROM [Almacen].[tblrec_Histrecibos] 
            ORDER BY [Date] ASC
        """
        cursor.execute(consulta)
        
        columnas = [col[0] for col in cursor.description]
        registros = [dict(zip(columnas, fila)) for fila in cursor.fetchall()]

    return render(request, 'app_listado/listado.html', {'registros': registros})

#--- Detalles de item y guardado ---#
def detalle_item(request, item_id):
    # PASO 5: Si el auditor ingresó las fechas/cantidades y dio a "Guardar"
    if request.method == 'POST':
        fecha_auditor = request.POST.get('fecha_auditor') # El formato MMDDYYYY que mencionaste
        cantidad_auditor = request.POST.get('cantidad_auditor')
        # (Faltaría capturar la 3ra caja de texto, puedes agregarla aquí)

        with connection.cursor() as cursor:
            # Query para actualizar la información ingresada por el auditor
            consulta_update = """
                UPDATE [Almacen].[tblrec_Histrecibos]
                SET FechaAuditoria = %s, CantidadAuditoria = %s
                WHERE id_material = %s
            """
            cursor.execute(consulta_update, [fecha_auditor, cantidad_auditor, item_id])
            
        messages.success(request, "Información validada y guardada exitosamente.")
        return redirect('listado_items') # Lo regresa al listado general

# PASO 3: Si el auditor solo dio CLIC al Número de Parte, traemos la info de almacén
    detalle = None
    with connection.cursor() as cursor:
        # Buscamos Item, Supplier, Date y Quantity basándonos en tu tabla histórica
        consulta_select = """
            SELECT Item, Supplier, [Date], Quantity 
            FROM [Almacen].[tblrec_Histrecibos] 
            WHERE id_material = %s
        """
        cursor.execute(consulta_select, [item_id])
        fila = cursor.fetchone()
        
        if fila:
            columnas = [col[0] for col in cursor.description]
            detalle = dict(zip(columnas, fila))
    return render(request, 'app_listado/detalle.html', {'detalle': detalle})