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

    # Menú Principal, Autenticación y Navegación Central
    path('', include('main.urls')),

    # Módulo de Recepción e Importación de Almacén (Excel y Priorización)
    path('recepcion/', include('recepcion.urls')),

    # Módulo de Listado e Inspección Física AQL C=0 (Cola, Prioridades y Medición)
    path('listado-inspeccion/', include('listado_inspeccion.urls')),

    # Módulo de Administración de Números de Parte (Catálogo, ECO, AQL C=0, Skip Lot)
    path('adm-numeros/', include('adm_numeros.urls')),

    # Módulo de Reportes, Historial y Trazabilidad de Inspecciones Concluidas
    path('reportes/', include('reportes.urls')),
]
