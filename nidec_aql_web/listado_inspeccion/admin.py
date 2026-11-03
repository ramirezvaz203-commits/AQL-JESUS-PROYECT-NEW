"""
=============================================================================
ADMINISTRACIÓN DJANGO: LISTADO E INSPECCIÓN AQL (listado_inspeccion)
=============================================================================
Registra el modelo ColaInspeccion en el panel administrativo de Django
para seguimiento técnico de lotes asignados y su estado de evaluación.
=============================================================================
"""

from django.contrib import admin
from listado_inspeccion.models import ColaInspeccion


@admin.register(ColaInspeccion)
class ColaInspeccionAdmin(admin.ModelAdmin):
    """Configuración de listado y filtros para la cola de inspección activa."""
    list_display = ('id_cola', 'num_parte', 'cantidad_confirmada', 'fecha_auditor', 'auditor', 'estado', 'fecha_registro')
    list_filter = ('estado', 'auditor')
    search_fields = ('num_parte', 'auditor', 'fecha_auditor')
