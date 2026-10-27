from django.contrib import admin
from main.models import PerfilUsuario


@admin.register(PerfilUsuario)
class PerfilUsuarioAdmin(admin.ModelAdmin):
    list_display = ('user', 'planta')
    list_filter = ('planta',)
    search_fields = ('user__username', 'user__first_name', 'user__last_name')
