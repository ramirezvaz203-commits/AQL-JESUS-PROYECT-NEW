from django.shortcuts import render, redirect
from django.db import connection
from django.contrib import messages

def listado_view(request):
    return render(request, 'listado/listado.html')

def listado_items(request):
    registros = []
    with connection.cursor() as cursor:

        consulta = """
            SELECT id_T, Item, Prioridad, [DateT]
            FROM [dbo].[tblrec_materialinspeccion3]
            ORDER BY [DateT] ASC
        """
        cursor.execute(consulta)

        columnas = [col[0] for col in cursor.description]
        registros = [dict(zip(columnas, fila)) for fila in cursor.fetchall()]

    return render(request, 'listado/listado.html', {'registros': registros})