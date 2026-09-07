from django.urls import path
from . import views

urlpatterns = [
    path('', views.listado, name='listado_items'),
    path('detalle/<int:item_id>/', views.detalle_item, name='detalle_item'),
]