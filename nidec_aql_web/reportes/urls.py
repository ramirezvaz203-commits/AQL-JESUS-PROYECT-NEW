"""
=============================================================================
RUTAS: REPORTES, HISTORIAL Y TRAZABILIDAD - NIDEC AQL
=============================================================================
"""

from django.urls import path
from reportes import views

app_name = 'reportes'

urlpatterns = [
    # Consulta de historial y filtros
    path('', views.listado_registros_view, name='listado'),

    # Exportación a archivo Excel (.xlsx) con filtros aplicados
    path('exportar-excel/', views.exportar_excel_view, name='exportar_excel'),

    # Endpoint AJAX para modificar el estado (dictamen) de una inspección
    path('api/modificar-estado/', views.modificar_estado_ajax, name='modificar_estado'),

    # Endpoint AJAX para modificar únicamente el número de lote de una inspección
    path('api/modificar-lote/', views.modificar_lote_ajax, name='modificar_lote'),

    # Endpoint AJAX para impresión de etiquetas Zebra FIR-004
    path('api/imprimir-etiqueta/', views.imprimir_etiqueta_reportes_ajax, name='imprimir_etiqueta'),

    # Endpoint AJAX para consultar características inspeccionadas por id_registro
    path('api/detalles-inspeccion/', views.obtener_detalles_inspeccion_ajax, name='detalles_inspeccion'),
]
