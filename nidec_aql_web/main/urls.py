"""
=============================================================================
NIDEC MOTORES REYNOSA - CONTROL DE CALIDAD AQL
Enrutamiento URL de la Aplicación Central (main.urls)
=============================================================================
"""

from django.urls import path
from main import views

app_name = 'main'

urlpatterns = [
    # Dashboard y Menú Principal
    path('', views.index_view, name='index'),

    # Autenticación y Sesiones Nativas
    path('login/', views.login_view, name='login'),
    path('logout/', views.logout_view, name='logout'),

    # Gestión de Cuentas, Roles y Permisos RBAC
    path('gestion-cuentas/', views.gestion_cuentas_view, name='gestion_cuentas'),
    path('gestion-cuentas/<int:user_id>/toggle-status/', views.toggle_usuario_status_view, name='toggle_usuario_status'),
    path('gestion-cuentas/<int:user_id>/eliminar/', views.eliminar_usuario_view, name='eliminar_usuario'),
]
