"""
=============================================================================
NIDEC MOTORES REYNOSA - CONTROL DE CALIDAD AQL
Registro del Modelo PerfilUsuario en el Panel de Administración de Django
=============================================================================
"""

from django.contrib import admin
from main.models import PerfilUsuario


@admin.register(PerfilUsuario)
class PerfilUsuarioAdmin(admin.ModelAdmin):
    """
    Configuración administrativa para visualizar y filtrar la relación 1:1
    entre usuarios del sistema (`auth_user`) y su Planta asignada (10 = Reynosa, 20 = Monterrey).
    """
    list_display = ('user', 'planta')
    list_filter = ('planta',)
    search_fields = ('user__username', 'user__first_name', 'user__last_name')
