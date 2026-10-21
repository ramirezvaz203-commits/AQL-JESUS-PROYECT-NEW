"""
=============================================================================
RUTAS: HISTORIAL Y REGISTRO DE INSPECCIONES - NIDEC AQL
=============================================================================
"""

from django.urls import path
from . import views

app_name = 'registro_inspeccion'

urlpatterns = [
    # Consulta de historial y filtros
    path('', views.listado_registros_view, name='listado'),

    # Endpoint AJAX para modificar el estado (dictamen) de una inspección
    path('api/modificar-estado/', views.modificar_estado_ajax, name='modificar_estado'),
]
