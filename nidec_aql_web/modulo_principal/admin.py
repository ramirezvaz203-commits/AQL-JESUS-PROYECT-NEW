from django.contrib import admin
from modulo_principal.models import caracteristicas, herramientas


@admin.register(caracteristicas)
class CaracteristicasAdmin(admin.ModelAdmin):
    list_display = (
        'id_parte',
        'num_parte',
        'caracteristica',
        'categoria',
        'met_inspeccion',
        'proveedor',
        'aql_actual_medible',
        'aql_actual_visual',
    )
    search_fields = ('num_parte', 'caracteristica', 'proveedor', 'descripcion')
    list_filter = ('categoria', 'met_inspeccion', 'skip_lot_habilitado')
    ordering = ('num_parte', 'id_parte')


@admin.register(herramientas)
class HerramientasAdmin(admin.ModelAdmin):
    list_display = ('id_herramienta', 'descripcion')
    search_fields = ('descripcion',)
    ordering = ('id_herramienta',)

