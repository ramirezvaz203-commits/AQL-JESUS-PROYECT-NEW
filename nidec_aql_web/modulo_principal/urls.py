from django.urls import path
from modulo_principal import views_principal
from modulo_principal import views_inspeccion

app_name = 'modulo_principal'

urlpatterns = [
    path('', views_principal.prioridades_asignadas_view, name='prioridades'),
    path('inspeccion/<int:id_principal>/',views_inspeccion.inspeccion_view, name='inspeccion'),
    path('inspeccion/evaluar/', views_inspeccion.evaluar_medicion_ajax, name='evaluar_medicion')
]