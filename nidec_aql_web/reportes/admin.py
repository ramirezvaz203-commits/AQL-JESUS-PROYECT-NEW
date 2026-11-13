"""
=============================================================================
ADMINISTRACIÓN DJANGO: REPORTES E HISTORIAL DE CALIDAD (reportes)
=============================================================================
Registra el modelo RegistroInspeccion en el panel administrativo de Django
para consulta y auditoría técnica de los dictámenes de calidad emitidos.
=============================================================================
"""

from django.contrib import admin
from reportes.models import RegistroInspeccion, DetalleInspeccion


@admin.register(RegistroInspeccion)
class RegistroInspeccionAdmin(admin.ModelAdmin):
    """Configuración administrativa para el historial de registros de inspección."""
    list_display = ('id_registro', 'fecha', 'hora_inspeccion', 'lote', 'num_parte', 'proveedor', 'inspector', 'estado')
    search_fields = ('lote', 'num_parte', 'proveedor', 'inspector', 'descripcion')
    list_filter = ('estado', 'fecha', 'tipo_lote')
    readonly_fields = ('id_registro',)
    ordering = ('-fecha', '-id_registro')


@admin.register(DetalleInspeccion)
class DetalleInspeccionAdmin(admin.ModelAdmin):
    """Configuración administrativa para el detalle de características inspeccionadas."""
    list_display = (
        'id_inspeccion', 'id_registro', 'lote', 'num_parte', 'proveedor',
        'componente', 'caracteristica', 'lectura', 'met_inspeccion', 'estado', 'fecha_registro'
    )
    search_fields = ('id_registro', 'lote', 'num_parte', 'proveedor', 'caracteristica', 'met_inspeccion', 'inspector')
    list_filter = ('estado', 'met_inspeccion', 'estado_registro')
    readonly_fields = ('id_inspeccion',)
    ordering = ('-id_inspeccion',)
