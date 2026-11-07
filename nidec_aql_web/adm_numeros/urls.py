"""
=============================================================================
NIDEC MOTORES REYNOSA - CONTROL DE CALIDAD AQL
Enrutamiento URL de Administración de Números de Parte (adm_numeros.urls)
Incluye la vista principal del catálogo y los endpoints REST/AJAX de consulta,
guardado transaccional, eliminación y evaluación Skip-Lot.
=============================================================================
"""

from django.urls import path
from adm_numeros import views

app_name = 'adm_numeros'

urlpatterns = [
    # 1. Interfaz principal de administración de números de parte
    path('', views.agregar_num_parte_view, name='adm_num_parte'),
    path('administrar-numeros-parte/', views.agregar_num_parte_view, name='adm_num_parte_alias'),

    # 2. APIs JSON para búsqueda, autocompletado, persistencia y motor Skip-Lot
    path('api/nps/', views.api_get_nps, name='api_get_nps'),
    path('api/proveedores/', views.api_get_proveedores, name='api_get_proveedores'),
    path('api/detalles-np/', views.api_get_detalles_np, name='api_get_detalles_np'),
    path('api/herramientas/', views.api_get_herramientas, name='api_get_herramientas'),
    path('api/guardar-np/', views.api_guardar_np, name='api_guardar_np'),
    path('api/agregar-caracteristica/', views.api_agregar_caracteristica, name='api_agregar_caracteristica'),
    path('api/eliminar-np/', views.api_eliminar_np, name='api_eliminar_np'),
    path('api/eliminar-proveedor/', views.api_eliminar_proveedor, name='api_eliminar_proveedor'),
    path('api/evaluar-skiplot/', views.api_evaluar_lote_skiplot, name='api_evaluar_lote_skiplot'),

    # 3. Aliases retrocompatibles con prefijo administrar-numeros-parte
    path('administrar-numeros-parte/api/nps/', views.api_get_nps),
    path('administrar-numeros-parte/api/proveedores/', views.api_get_proveedores),
    path('administrar-numeros-parte/api/detalles-np/', views.api_get_detalles_np),
    path('administrar-numeros-parte/api/herramientas/', views.api_get_herramientas),
    path('administrar-numeros-parte/api/guardar-np/', views.api_guardar_np),
    path('administrar-numeros-parte/api/agregar-caracteristica/', views.api_agregar_caracteristica),
    path('administrar-numeros-parte/api/eliminar-np/', views.api_eliminar_np),
    path('administrar-numeros-parte/api/eliminar-proveedor/', views.api_eliminar_proveedor),
    path('administrar-numeros-parte/api/evaluar-skiplot/', views.api_evaluar_lote_skiplot),
]
