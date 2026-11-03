"""
=============================================================================
NIDEC MOTORES REYNOSA - CONTROL DE CALIDAD AQL
Enrutamiento URL del Módulo de Herramientas Disponibles (herramientas.urls)
Rutas para el panel de inventario e interacciones asíncronas (CRUD vía AJAX).
=============================================================================
"""

from django.urls import path
from . import views

app_name = 'herramientas'

urlpatterns = [
    # 1. Vista principal del catálogo e inventario de instrumentos de medición
    path('', views.panel_herramientas_view, name='panel_herramientas'),

    # 2. Endpoints AJAX (POST JSON) para alta, actualización de stock/nombre y baja
    path('api/agregar/', views.agregar_herramienta_ajax, name='agregar_herramienta_ajax'),
    path('api/actualizar/', views.actualizar_herramienta_ajax, name='actualizar_herramienta_ajax'),
    path('api/eliminar/', views.eliminar_herramienta_ajax, name='eliminar_herramienta_ajax'),
]
