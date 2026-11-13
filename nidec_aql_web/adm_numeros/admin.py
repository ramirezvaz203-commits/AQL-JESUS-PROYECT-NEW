"""
=============================================================================
NIDEC MOTORES REYNOSA - CONTROL DE CALIDAD AQL
Registro Administrativo de los Modelos del Catálogo de Números de Parte
=============================================================================
"""

from django.contrib import admin
from adm_numeros.models import (
    tblrec_catalogonp,
    tblrec_partprov,
    tblrec_caracteristicas,
    herramientas,
)


@admin.register(tblrec_catalogonp)
class CatalogoNpAdmin(admin.ModelAdmin):
    """Administración del catálogo maestro de Números de Parte y cambios ECO."""
    list_display = ('num_parte', 'descripcion', 'num_eco')
    search_fields = ('num_parte', 'descripcion')
    ordering = ('num_parte',)


@admin.register(tblrec_partprov)
class PartProvAdmin(admin.ModelAdmin):
    """Administración de la relación Parte-Proveedor, niveles AQL y estado Skip-Lot."""
    list_display = (
        'id_partprov',
        'num_parte',
        'proveedor',
        'aql_actual_medible',
        'aql_actual_visual',
        'skiplot_habilitado',
    )
    search_fields = ('num_parte__num_parte', 'proveedor')
    list_filter = ('skiplot_habilitado',)
    ordering = ('num_parte', 'proveedor')


@admin.register(tblrec_caracteristicas)
class CaracteristicasAdmin(admin.ModelAdmin):
    """Administración de las características dimensionales/visuales y sus tolerancias."""
    list_display = (
        'id_caracteristica',
        'num_parte',
        'caracteristica',
        'menos',
        'mas',
        'categoria',
        'met_inspeccion',
    )
    search_fields = ('num_parte__num_parte', 'caracteristica')
    list_filter = ('categoria', 'met_inspeccion')
    ordering = ('num_parte', 'id_caracteristica')


@admin.register(herramientas)
class HerramientasAdmin(admin.ModelAdmin):
    """Administración del catálogo de instrumentos y métodos de inspección."""
    list_display = (
        'id_herramienta',
        'gage_nid',
        'descripcion',
        'estado_cal',
        'ultima_cal',
        'proxima_cal',
        'tipo_cal',
        'condicion',
        'cantidad_disponible',
    )
    search_fields = ('gage_nid', 'descripcion', 'estado_cal', 'tipo_cal', 'condicion')
    ordering = ('id_herramienta',)
