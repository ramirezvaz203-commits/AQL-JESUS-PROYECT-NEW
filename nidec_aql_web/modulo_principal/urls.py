from django.urls import path
from modulo_principal import views_principal
from modulo_principal import views_inspeccion
from modulo_principal import views_adm_numparte
from modulo_principal import views_impresion

app_name = 'modulo_principal'

urlpatterns = [
    path('', views_principal.prioridades_asignadas_view, name='prioridades'),
    path('administrar-numeros-parte/', views_adm_numparte.agregar_num_parte_view, name='adm_num_parte'),
    path('administrar-numeros-parte/api/nps/', views_adm_numparte.api_get_nps, name='api_get_nps'),
    path('administrar-numeros-parte/api/proveedores/', views_adm_numparte.api_get_proveedores, name='api_get_proveedores'),
    path('administrar-numeros-parte/api/detalles-np/', views_adm_numparte.api_get_detalles_np, name='api_get_detalles_np'),
    path('administrar-numeros-parte/api/herramientas/', views_adm_numparte.api_get_herramientas, name='api_get_herramientas'),
    path('administrar-numeros-parte/api/guardar-np/', views_adm_numparte.api_guardar_np, name='api_guardar_np'),
    path('administrar-numeros-parte/api/eliminar-np/', views_adm_numparte.api_eliminar_np, name='api_eliminar_np'),
    path('inspeccion/<int:id_principal>/',views_inspeccion.inspeccion_view, name='inspeccion'),
    path('inspeccion/evaluar/', views_inspeccion.evaluar_medicion_ajax, name='evaluar_medicion'),
    path('inspeccion/panel-medicion/', views_inspeccion.panel_medicion_frame_view, name='panel_medicion_frame'),
    path('inspeccion/panel-visual/', views_inspeccion.panel_visual_frame_view, name='panel_visual_frame'),
    path('inspeccion/dictamen/', views_inspeccion.dictamen_final_ajax, name='dictamen_final'),
    path('inspeccion/guardar-cierre/', views_inspeccion.guardar_cierre_lote_ajax, name='guardar_cierre'),
    path('inspeccion/imprimir-etiqueta/', views_impresion.imprimir_etiqueta_ajax, name='imprimir_etiqueta'),
    path('inspeccion/buscar-dibujo/', views_inspeccion.buscar_dibujo_ajax, name='buscar_dibujo'),
    path('inspeccion/ver-dibujo/', views_inspeccion.ver_dibujo_pdf_view, name='ver_dibujo'),
]