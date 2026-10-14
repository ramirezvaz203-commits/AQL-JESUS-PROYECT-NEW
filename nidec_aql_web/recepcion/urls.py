from django.urls import path
from . import views

app_name = 'recepcion'

urlpatterns = [
    # Vista principal: Renderiza el panel y procesa el archivo Excel (POST)
    path('', views.panel_recepcion_view, name='panel'),

    # API AJAX (Oculta): Actualiza campos inline (Item, Qty, Supplier, Prioridad) en tiempo real
    path('api/actualizar-material/', views.api_actualizar_material, name='api_actualizar_material'),
]

