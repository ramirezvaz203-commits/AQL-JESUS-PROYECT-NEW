"""
=============================================================================
RUTAS: LISTADO E INSPECCIÓN FÍSICA AQL C=0 - NIDEC AQL
Integra la cola de selección de material de almacén, cola de prioridades asignadas
y la estación física de medición dimensional, visuales y dictamen.
=============================================================================
"""

from django.urls import path
from listado_inspeccion import views_listado
from listado_inspeccion import views_prioridades
from listado_inspeccion import views_inspeccion
from listado_inspeccion import views_impresion

app_name = 'listado_inspeccion'

urlpatterns = [
    # 1. Cola de Materiales / Listado de Inspección de Almacén
    path('', views_listado.listado_view, name='listado'),
    path('inicio/', views_listado.listado_view, name='inicio'),

    # 2. Cola de Prioridades Asignadas al Auditor
    path('prioridades/', views_prioridades.prioridades_asignadas_view, name='prioridades'),

    # 3. Estación de Auditoría Física AQL C=0
    path('inspeccion/<int:id_principal>/', views_inspeccion.inspeccion_view, name='inspeccion'),
    path('inspeccion/evaluar/', views_inspeccion.evaluar_medicion_ajax, name='evaluar_medicion'),
    path('inspeccion/corregir-lectura/', views_inspeccion.corregir_lectura_ajax, name='corregir_lectura'),
    path('inspeccion/panel-medicion/', views_inspeccion.panel_medicion_frame_view, name='panel_medicion_frame'),
    path('inspeccion/panel-visual/', views_inspeccion.panel_visual_frame_view, name='panel_visual_frame'),
    path('inspeccion/registrar-caracteristica/', views_inspeccion.registrar_caracteristica_ajax, name='registrar_caracteristica'),
    path('inspeccion/reiniciar/', views_inspeccion.reiniciar_inspeccion_ajax, name='reiniciar_inspeccion'),
    path('inspeccion/dictamen/', views_inspeccion.dictamen_final_ajax, name='dictamen_final'),
    path('inspeccion/guardar-cierre/', views_inspeccion.guardar_cierre_lote_ajax, name='guardar_cierre'),
    path('inspeccion/imprimir-etiqueta/', views_impresion.imprimir_etiqueta_ajax, name='imprimir_etiqueta'),
    path('inspeccion/buscar-dibujo/', views_inspeccion.buscar_dibujo_ajax, name='buscar_dibujo'),
    path('inspeccion/ver-dibujo/', views_inspeccion.ver_dibujo_pdf_view, name='ver_dibujo'),
    path('inspeccion/evaluar-skiplot/', views_inspeccion.evaluar_skiplot_lote_ajax, name='evaluar_skiplot_lote'),
    path('inspeccion/aprobar-skiplot/', views_inspeccion.aprobar_skiplot_lote_ajax, name='aprobar_skiplot_lote'),
    path('inspeccion/descartar-skiplot/', views_inspeccion.descartar_skiplot_ajax, name='descartar_skiplot'),
    path('inspeccion/actualizar-proveedor/', views_inspeccion.actualizar_proveedor_lote_ajax, name='actualizar_proveedor_lote'),
]

