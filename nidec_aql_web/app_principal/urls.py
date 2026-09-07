from django.urls import path, include

urlpatterns = [
    path('listado/', include('app_listado.urls')),
]