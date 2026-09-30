from django.urls import path
from modulo_principal import views_principal
from modulo_principal import views_inspeccion
from modulo_principal import views_agregar_num_parte

app_name = 'modulo_principal'

urlpatterns = [
    path('', views_principal.prioridades_asignadas_view, name='prioridades'),
    path('agregar-numeros-parte/', views_agregar_num_parte.agregar_num_parte_view, name='agregar_numeros_parte'),
    path('inspeccion/<int:id_principal>/',views_inspeccion.inspeccion_view, name='inspeccion'),
    path('inspeccion/evaluar/', views_inspeccion.evaluar_medicion_ajax, name='evaluar_medicion'),
    path('inspeccion/panel-medicion/', views_inspeccion.panel_medicion_frame_view, name='panel_medicion_frame'),
    path('inspeccion/panel-visual/', views_inspeccion.panel_visual_frame_view, name='panel_visual_frame'),
    path('inspeccion/dictamen/', views_inspeccion.dictamen_final_ajax, name='dictamen_final'),
    path('inspeccion/guardar-cierre/', views_inspeccion.guardar_cierre_lote_ajax, name='guardar_cierre'),
]