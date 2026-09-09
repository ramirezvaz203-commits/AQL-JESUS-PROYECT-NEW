from django.urls import path
from . import views

app_name = 'listado'

urlpatterns = [
    path('', views.listado_view, name='listado'),
    path('detalle/<int:item_id>/', views.listado_items, name='listado_items'),
]