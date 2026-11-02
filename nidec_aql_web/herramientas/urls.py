from django.urls import path
from . import views

app_name = 'herramientas'

urlpatterns = [
    path('', views.panel_herramientas_view, name='panel_herramientas'),
    path('api/agregar/', views.agregar_herramienta_ajax, name='agregar_herramienta_ajax'),
    path('api/actualizar/', views.actualizar_herramienta_ajax, name='actualizar_herramienta_ajax'),
    path('api/eliminar/', views.eliminar_herramienta_ajax, name='eliminar_herramienta_ajax'),
]

