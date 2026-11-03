"""
=============================================================================
ADMINISTRACIÓN DJANGO: RECEPCIÓN E IMPORTACIONES (recepcion)
=============================================================================
Registra el modelo HistRecibos en el panel administrativo de Django para
auditoría técnica de los lotes crudos importados desde almacén.
=============================================================================
"""

from django.contrib import admin
from recepcion.models import HistRecibos


@admin.register(HistRecibos)
class HistRecibosAdmin(admin.ModelAdmin):
    """Configuración de listado, búsqueda y filtros para el histórico de recibos."""
    list_display = ('id_material', 'transaction', 'item', 'quantity', 'uom', 'supplier', 'date')
    search_fields = ('item', 'supplier', 'transaction', 'packing_slip', 'order')
    list_filter = ('transaction', 'uom')
    readonly_fields = ('id_material',)
    ordering = ('-date',)
