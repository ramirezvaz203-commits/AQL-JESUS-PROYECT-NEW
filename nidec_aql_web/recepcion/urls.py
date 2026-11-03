"""
=============================================================================
ENRUTADOR DEL MÓDULO: RECEPCIÓN E IMPORTACIONES DE ALMACÉN (recepcion)
=============================================================================
Expone las rutas del panel de carga de archivos Excel de almacén, exportación
de historial filtrado a Excel y endpoints AJAX para previsualización,
edición en línea y baja de lotes recibidos.
=============================================================================
"""

from django.urls import path
from . import views

app_name = 'recepcion'

urlpatterns = [
    # Vista principal: Renderiza el panel y procesa el archivo Excel (POST)
    path('', views.panel_recepcion_view, name='panel'),

    # Exportación a formato Excel (.xlsx) con filtros aplicados
    path('exportar-excel/', views.exportar_excel_recepcion_view, name='exportar_excel'),

    # API AJAX: Actualiza campos inline (Qty, Supplier, Prioridad, Tipo, Transaction) en tiempo real
    path('api/actualizar-material/', views.api_actualizar_material, name='api_actualizar_material'),

    # API AJAX: Elimina un lote recibido de la base de datos (HistRecibos, MaterialInspec y ColaInspeccion)
    path('api/eliminar-material/', views.api_eliminar_material, name='api_eliminar_material'),

    # API AJAX: Previsualiza el archivo Excel detectando partes y filas para configuración previa
    path('api/analizar-archivo/', views.api_analizar_archivo_excel, name='api_analizar_archivo'),
]
