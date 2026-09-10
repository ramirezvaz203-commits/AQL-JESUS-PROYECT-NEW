from django.urls import path
from listado import views

app_name = 'listado'

urlpatterns = [
    path('', views.listado_view, name='inicio'),
    path('detalle/<int:item_id>/', views.listado_items, name='detalle')
    ]