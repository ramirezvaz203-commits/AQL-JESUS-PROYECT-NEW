from django.urls import path
from . import views

app_name = 'app_listado'

urlpatterns = [
    path('histrecibos/', views.listado_items, name='listado_items'),
]