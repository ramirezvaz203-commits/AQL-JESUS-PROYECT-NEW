from django.urls import path
from . import views

app_name = 'registro_inspeccion'

urlpatterns = [
    path('', views.listado_registros_view, name='listado'),
]