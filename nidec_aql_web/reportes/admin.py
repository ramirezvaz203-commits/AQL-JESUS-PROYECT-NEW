"""
=============================================================================
ADMINISTRACIÓN DJANGO: REPORTES E HISTORIAL DE CALIDAD (reportes)
=============================================================================
Registra el modelo RegistroInspeccion en el panel administrativo de Django
para consulta y auditoría técnica de los dictámenes de calidad emitidos.
=============================================================================
"""

from django.contrib import admin
from reportes.models import RegistroInspeccion


@admin.register(RegistroInspeccion)
class RegistroInspeccionAdmin(admin.ModelAdmin):
    """Configuración administrativa para el historial de registros de inspección."""
    list_display = ('id_registro', 'fecha', 'hora_inspeccion', 'lote', 'num_parte', 'proveedor', 'inspector', 'estado')
    search_fields = ('lote', 'num_parte', 'proveedor', 'inspector', 'descripcion')
    list_filter = ('estado', 'fecha', 'tipo_lote')
    readonly_fields = ('id_registro',)
    ordering = ('-fecha', '-id_registro')
