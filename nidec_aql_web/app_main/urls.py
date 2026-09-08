from django.urls import path, include
from . import views

app_name = 'app_main'

urlpatterns = [
    path('listado/', include('app_listado.urls')),
    path('panel/', views.panel_listado, name='panel_listado'),
    path('', views.redirect_to_panel, name='redirect_to_panel'),
   
]