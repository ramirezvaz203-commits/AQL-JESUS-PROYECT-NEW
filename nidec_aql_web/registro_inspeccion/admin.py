from django.contrib import admin
from registro_inspeccion.models import RegistroInspeccion


@admin.register(RegistroInspeccion)
class RegistroInspeccionAdmin(admin.ModelAdmin):
    list_display = (
        'id_registro',
        'num_parte',
        'inspector',
        'lote',
        'estado',
        'fecha',
        'hora_inspeccion',
        'num_or',
    )
    search_fields = ('num_parte', 'inspector', 'lote', 'num_or', 'proveedor')
    list_filter = ('estado', 'fecha', 'inspector')
    ordering = ('-fecha', '-hora_inspeccion')

