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

    # Endpoint AJAX para detalles de características inspeccionadas por número de parte
    path('api/detalles-caracteristicas/', views.detalles_caracteristicas_ajax, name='detalles_caracteristicas'),

    # Exportación a Excel (.xlsx) de características inspeccionadas filtradas
    path('exportar-detalles-excel/', views.exportar_detalles_excel_view, name='exportar_detalles_excel'),

    # Formato FIR-001 ("RECHAZADO NO USAR"): folio consecutivo, generación de Excel, envío por correo y consulta histórica
    path('consecutivo-rechazos/', views.consecutivo_rechazos_view, name='consecutivo_rechazos'),
    path('consecutivo-rechazos/exportar-excel/', views.exportar_consecutivo_rechazos_excel_view, name='exportar_consecutivo_rechazos_excel'),
    path('api/fir001/folio/', views.obtener_folio_fir001_ajax, name='obtener_folio_fir001'),
    path('api/fir001/generar-excel/', views.generar_excel_fir001_view, name='generar_excel_fir001'),
    path('api/fir001/enviar-correo/', views.enviar_correo_fir001_ajax, name='enviar_correo_fir001'),
    path('api/fir001/correos-sesion/', views.guardar_correos_sesion_fir001_ajax, name='guardar_correos_sesion_fir001'),
    path('api/fir001/calcular-horas-hombre/', views.calcular_horas_hombre_fir001_ajax, name='calcular_horas_hombre_fir001'),
]
