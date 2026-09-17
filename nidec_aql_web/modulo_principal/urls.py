from django.urls import path
from modulo_principal import views_principal
from modulo_principal import views_inspeccion

app_name = 'modulo_principal'

urlpatterns = [
    path('', views_principal.prioridades_asignadas_view, name='prioridades'),
]