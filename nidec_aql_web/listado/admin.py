from django.contrib import admin
from listado.models import MaterialInspec


@admin.register(MaterialInspec)
class MaterialInspecAdmin(admin.ModelAdmin):
    list_display = ('id', 'Item', 'qty', 'UOm', 'Supplier', 'Prioridad', 's_transaction', 'DateT')
    search_fields = ('Item', 'Supplier', 's_transaction')
    list_filter = ('Prioridad', 's_transaction')
    ordering = ('-id',)

