"""
=============================================================================
NIDEC MOTORES REYNOSA - SISTEMA DE CONTROL DE CALIDAD AQL
Rutas Principales del Proyecto (Root URLconf)
=============================================================================
"""

from django.contrib import admin
from django.urls import include, path

urlpatterns = [
    # Panel de administración de Django
    path('admin/', admin.site.urls),

    # Menú Principal y Navegación Central
    path('', include('main.urls')),

    # Módulo de Recepción e Importación de Almacén (Excel y Priorización)
    path('recepcion/', include('recepcion.urls')),

    # Cola de Materiales para Inspección de Auditores
    path('listado/', include('listado.urls')),

    # Módulo Principal: Muestreo AQL C=0, Medición, Planos PDF y Etiquetas
    path('modulo_principal/', include('modulo_principal.urls')),

    # Historial y Trazabilidad de Inspecciones Concluidas
    path('registro_inspeccion/', include('registro_inspeccion.urls')),
]

