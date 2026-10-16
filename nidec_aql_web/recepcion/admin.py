from django.contrib import admin
from recepcion.models import HistRecibos


@admin.register(HistRecibos)
class HistRecibosAdmin(admin.ModelAdmin):
    list_display = ('id_material', 'transaction', 'item', 'quantity', 'uom', 'supplier', 'date')
    search_fields = ('item', 'supplier', 'transaction', 'packing_slip', 'order')
    list_filter = ('transaction', 'uom')
    readonly_fields = ('id_material',)
    ordering = ('-date',)

